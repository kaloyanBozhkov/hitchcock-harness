// A talk's recording on its way from the phone, in pieces while it still runs. Until it ends it is <talk>/.incoming/<take>.m4a, which
// no address serves, with <take>.json beside it: what part it is and when it began. The file's own length is how much is here, so
// nothing else can go wrong about it, also after the app was stopped in the middle of a write: the page goes on from there, a piece
// that comes twice changes nothing, and one that would leave a gap is refused with how much there is. Without its .json, or with one
// that does not read, it is still a recording: that is made again (mend).
// Ended, it is asked what it is (record/sound.ts) and becomes recordings/P02-1.m4a, byte for byte. One whose pieces stop coming is
// closed with what came. When more of it comes after all, a last piece from a phone that was locked, say, it goes on from what is
// here (reopen), and the longer one counts.
//
// Two rules keep what came:
//  - all of this happens in the talk's one turn (store.ts withTurn): a function that wants a `Held` talk has it;
//  - sound is taken away in one place only (discard), and only when a kept recording holds the very same bytes. It is never emptied or
//    written over. What is no sound recording is set aside (<take>.refused.m4a), and what nobody can explain is moved to .incoming/aside/.
import path from 'node:path';
import { isLanguage, isSoundKind, PART_BYTES, PIECE_BYTES, SOUND_KINDS, type SoundKind, type Coming, type Have, type Language, type Seen, type TalkView } from '@/lib/talk';
import { asRecord } from '../films/util';
import { RecordRefused } from '../record/sheet';
import { shared } from '../record/shared';
import { soundOf } from '../record/sound';
import { append, folder, joined, named, namesIn, read, readText, realOf, remove, rename, same, statOf, TalkRefused, tidy, write } from './files';
import { counting, hasRoom, NO_ROOM, numberOf, openTalk, PART, press, readPage, savePage, talkSlugs, talkView, withTurn, wrote, type Held, type PageFile, type Part, type Recording, type Talk } from './store';
import { lookAtWords, writeAgain, writeNow } from './write';

export const LIMITS = { bytes: PART_BYTES, seconds: 60 * 60, any: true as const };
const MAX_PARTS = 50;
const MAX_COMING = 4;
/** With no piece for this long, a recording is closed with what came. */
const QUIET_MS = 10 * 60 * 1000;
/** And for this long, when it stands in the way of a new one: a page sends a piece every few seconds. */
const SILENT_MS = 60 * 1000;

const TAKE = /^[A-Za-z0-9-]{8,64}$/;
const KIND = SOUND_KINDS.join('|');
const SOUND = new RegExp(`^([A-Za-z0-9-]{8,64})\\.(${KIND})$`);
const REFUSED = new RegExp(`^([A-Za-z0-9-]+)\\.refused(?:-(\\d+))?\\.(?:${KIND}|json)$`);
const KEPT = new RegExp(`^(P\\d+-\\d+)\\.(?:${KIND})$`);
/** A file that talk.py add put into inbox/, by what is in it. */
const HANDED = new RegExp(`^(added-[0-9a-f]{12})\\.(${KIND})$`);
/** `again`: that part, recorded once more. `file`: made elsewhere. `whole`: all of it came at once, and it needs no end. `mended`: its part and its language are a guess, until its page says them. */
interface Begun { take: string; part: string; ext: SoundKind; language: Language; at: string; again?: true; spare?: boolean; file?: true; whole?: true; mended?: true }

const INCOMING = '.incoming';
const RECORDINGS = 'recordings';
const INBOX = 'inbox';
const incoming = (name: string): string => path.join(INCOMING, name);
const soundIn = (b: Pick<Begun, 'take' | 'ext'>): string => incoming(`${b.take}.${b.ext}`);
const sizeOf = async (t: Talk, rel: string): Promise<number> => (await statOf(t.dir, rel))?.size ?? 0;
const takeOf = (x: unknown): string => { if (typeof x !== 'string' || !TAKE.test(x)) throw new TalkRefused('That is not a recording of this page.', 400); return x; };

/** `name`: the take, or what one that was set aside is called. */
async function begunOf(t: Talk, take: string, name = take): Promise<Begun | undefined> {
  let b: Record<string, unknown> | undefined;
  try { b = asRecord(JSON.parse((await readText(t.dir, incoming(`${name}.json`))) ?? '')); } catch (e) { if (e instanceof SyntaxError) return undefined; throw e; }
  if (b?.take !== take || !PART.test(String(b.part)) || !isSoundKind(b.ext) || !isLanguage(b.language) || typeof b.at !== 'string') return undefined;
  return b as unknown as Begun;
}
const writeBegun = (t: Held, b: Begun): Promise<void> => write(t.dir, incoming(`${b.take}.json`), `${JSON.stringify(b)}\n`);

/** Every recording on its way, the first begun first. */
async function begunIn(t: Talk): Promise<Begun[]> {
  const takes = (await namesIn(t.dir, INCOMING)).flatMap((f) => { const m = /^(.+)\.json$/.exec(f); return m && TAKE.test(m[1]) ? [m[1]] : []; });
  return (await Promise.all(takes.map((x) => begunOf(t, x)))).filter((b) => b !== undefined).sort((a, b) => a.at.localeCompare(b.at));
}

async function comingIn(t: Held): Promise<Omit<Coming, 'n'>[]> {
  return Promise.all((await begunIn(t)).map(async (b) => ({ take: b.take, part: b.part, at: b.at, bytes: await sizeOf(t, soundIn(b)) })));
}

/** The recordings a take became: one, or more when it went on after its end. The last one has the most of it. */
const madeOf = (page: PageFile, take: string): { part: Part; made: Recording } | undefined => {
  const part = page.parts.find((p) => p.recordings.some((r) => r.take === take));
  return part && { part, made: part.recordings.findLast((r) => r.take === take)! };
};
/** A new part's number. It is given once, when its recording begins, and to no other after that, whatever became of the first: one that is on
 *  its way or was set aside, as a phone that was locked in the first seconds leaves it, can still get the rest. So the numbers have the
 *  order in which the parts were begun, and one can be missing. */
async function nextPart(t: Talk): Promise<string> {
  const { page } = await readPage(t);
  const aside = (await namesIn(t.dir, INCOMING)).flatMap((f) => { const m = /^(([A-Za-z0-9-]+)\.refused(?:-\d+)?)\.json$/.exec(f); return m ? [[m[2], m[1]]] : []; });
  const others = [...await begunIn(t), ...(await Promise.all(aside.map(([take, name]) => begunOf(t, take, name)))).filter((b) => b !== undefined)];
  return `P${String(Math.max(0, ...[...page.parts, ...others].map((x) => numberOf(x.part))) + 1).padStart(2, '0')}`;
}

const ASIDE = incoming('aside');
/** Whether a file is this recording, all that came of it. */
const sameAs = (t: Talk, r: Recording, rel: string): Promise<boolean> => same(t.dir, r.tail ? [r.file, r.tail] : [r.file], rel);

/** The one place that takes sound away: when nothing is in it, or a kept recording holds the same. Any other is moved aside. */
async function discard(t: Held, rel: string): Promise<void> {
  const size = (await statOf(t.dir, rel))?.size;
  if (size === undefined) return;
  const kept = (await readPage(t)).page.parts.flatMap((p) => p.recordings).filter((r) => r.bytes === size);
  let is = !size;
  for (const r of kept) is ||= await sameAs(t, r, rel);
  if (is) { await remove(t.dir, rel); return; }
  if (path.dirname(rel) === ASIDE) return;
  await folder(t.dir, ASIDE);
  const taken = new Set(await namesIn(t.dir, ASIDE));
  const { name, ext } = path.parse(rel);
  for (let n = 1; ; n++) {
    const to = `${name}-${n}${ext}`;
    if (taken.has(to)) continue;
    await rename(t.dir, rel, path.join(ASIDE, to));
    console.warn(`[talk] ${t.slug}: ${size} bytes of sound that are in no part are kept in .incoming/aside/`);
    return;
  }
}

/** Sound with no .json that reads beside it: a power cut, or a hand from outside. Everything but the sound can be told again. */
async function mend(t: Held): Promise<void> {
  for (const f of await namesIn(t.dir, INCOMING)) {
    const m = SOUND.exec(f);
    if (!m || (await begunOf(t, m[1]))) continue;
    const [, take, ext] = m;
    const { page } = await readPage(t);
    const before = madeOf(page, take);
    // it is kept already, and the app was stopped between the last two steps of that
    if (before && (await sameAs(t, before.made, incoming(f)))) { await discard(t, incoming(f)); continue; }
    const st = await statOf(t.dir, incoming(f));
    await writeBegun(t, {
      take, ext: ext as SoundKind, part: before?.part.part ?? await nextPart(t), language: before?.made.language ?? page.language ?? t.language,
      at: before?.made.at ?? new Date(st?.mtimeMs ?? Date.now()).toISOString(), ...(before ? {} : { mended: true as const }),
    });
    console.warn(`[talk] ${t.slug}: a recording had lost what it is, and is a recording again (${st?.size ?? 0} bytes)`);
  }
}

/** A recording that ended, was closed or was set aside, on its way once more with all that came of it. `was`: it is kept, in this part. */
async function reopen(t: Held, take: string, was?: { part: Part; made: Recording }): Promise<Begun> {
  // up to all of it once more (files.ts append, joined)
  if (!(await hasRoom())) throw new TalkRefused(NO_ROOM, 507, was ? { have: was.made.bytes } : {});
  if (!was) {
    const aside = (await setAside(t, take)).at(-1)!;
    const b = await begunOf(t, take, aside.name);
    const { page } = await readPage(t);
    // its number is its own (nextPart). One from before that was so can have been given to another since: then it is a part beside that
    const taken = [...page.parts, ...await begunIn(t)].some((p) => p.part === b?.part);
    const own = b && (b.again || !taken) ? b.part : undefined;
    const back: Begun = { take, ext: aside.ext, part: own ?? await nextPart(t), ...(b?.again ? { again: true as const } : {}), ...(b?.file ? { file: true as const } : {}), language: b?.language ?? page.language ?? t.language, at: b?.at ?? new Date().toISOString(), ...(b?.spare === undefined ? {} : { spare: b.spare }), ...(b && !b.mended ? {} : { mended: true as const }) };
    if (aside.sound) await rename(t.dir, incoming(`${aside.name}.${aside.ext}`), soundIn(back));
    await writeBegun(t, back);
    await remove(t.dir, incoming(`${aside.name}.json`));
    return back;
  }
  const { made } = was;
  const b: Begun = { take, ext: path.extname(made.file).slice(1) as SoundKind, part: was.part.part, language: made.language, at: made.at, ...(made.spare === undefined ? {} : { spare: made.spare }) };
  await folder(t.dir, INCOMING);
  // one that the app was stopped at while it took it up is the same; anything else in its place is moved aside
  await discard(t, soundIn(b));
  if (made.tail) await joined(t.dir, [made.file, made.tail], soundIn(b)); else await named(t.dir, made.file, soundIn(b));
  await writeBegun(t, b);
  return b;
}

/** What was set aside of a take, the first one first: <take>.refused, then <take>.refused-2. One that nothing had come of has only its
 *  .json (no `sound`): its number and its place are kept. */
async function setAside(t: Talk, take: string): Promise<{ name: string; ext: SoundKind; n: number; sound: boolean }[]> {
  const names = await namesIn(t.dir, INCOMING);
  const found = names.flatMap((f) => { const m = REFUSED.exec(f); return m && m[1] === take ? [Number(m[2] ?? 1)] : []; });
  return Promise.all([...new Set(found)].sort((a, b) => a - b).map(async (n) => {
    const name = `${take}.refused${n > 1 ? `-${n}` : ''}`;
    const ext = SOUND_KINDS.find((e) => names.includes(`${name}.${e}`));
    return { name, ext: ext ?? (await begunOf(t, take, name))?.ext ?? 'm4a', n, sound: !!ext };
  }));
}
/** Sets one aside, beside whatever was before: its .json first, as that has its number. */
async function putAside(t: Held, b: Begun): Promise<void> {
  const n = ((await setAside(t, b.take)).at(-1)?.n ?? 0) + 1;
  const name = `${b.take}.refused${n > 1 ? `-${n}` : ''}`;
  await write(t.dir, incoming(`${name}.json`), `${JSON.stringify(b)}\n`);
  if (await sizeOf(t, soundIn(b))) await rename(t.dir, soundIn(b), incoming(`${name}.${b.ext}`)); else await remove(t.dir, soundIn(b));
  await remove(t.dir, incoming(`${b.take}.json`));
}

/** The page's state, as it is at the end of a turn. What is not written down yet has its turn behind the answer. */
async function answerOf(t: Held): Promise<TalkView> {
  const coming = await comingIn(t);
  await lookAtWords(t, coming.length);
  return talkView(t, coming);
}

export const viewOf = (slug: string): Promise<TalkView> => withTurn(slug, async (t) => { await closeQuiet(t); return answerOf(t); });

/** A press of the page. "I'm done" first closes what is on its way, so that it is in. The answer to a mend has the mended text. */
export async function pressed(slug: string, act: Parameters<typeof press>[1], input: Record<string, unknown>): Promise<TalkView> {
  const [t, view] = await withTurn(slug, async (held) => {
    await closeQuiet(held, act === 'done' ? 0 : QUIET_MS);
    await press(held, act, input);
    if (act === 'again') await writeAgain(held, String(input.part));
    return [held, act === 'mend' ? undefined : await answerOf(held)];
  });
  if (view) return view;
  if (!(await writeNow(t))) throw new TalkRefused('It is saved. Your Mac could not write it into the text yet, and tries again in a minute.', 409, { saved: true });
  return withTurn(slug, answerOf);
}

/** A recording begins; the page made its id. One that is known goes on from what is here, whatever became of it. */
export async function begin(slug: string, input: Record<string, unknown>): Promise<Have> {
  const take = takeOf(input.take);
  const { ext, language, part } = input;
  const spare = input.spare === true ? { spare: true as const } : {};
  const made = input.file === true ? { file: true as const } : {};
  if (!isSoundKind(ext) || !isLanguage(language) || (part !== undefined && !(typeof part === 'string' && PART.test(part))) || (input.spare !== undefined && input.spare !== true) || (input.file !== undefined && input.file !== true)) throw new TalkRefused('That is not a recording of this page.', 400);
  return withTurn(slug, async (t) => {
    const { page, text } = await readPage(t);
    if (part !== undefined && !page.parts.some((p) => p.part === part)) throw new TalkRefused('There is no such part.', 404);
    await mend(t);
    const before = madeOf(page, take);
    const there = (await begunOf(t, take)) ?? (!before && (await setAside(t, take)).length ? await reopen(t, take) : undefined);
    if (before && spare.spare && before.made.spare === undefined) {
      await savePage(t, text, withSpare(page, before.part, take), `${before.made.id}: it is not to count`);
      // another recording may count now, with other words
      await lookAtWords(t, (await begunIn(t)).length);
    }
    if (there) {
      // what a repair had to guess, its page knows
      if (there.mended || (spare.spare && there.spare === undefined)) await writeBegun(t, { ...there, ...spare, ...(there.mended ? { language, part: (part as string | undefined) ?? there.part, again: part !== undefined || there.again ? true : undefined, mended: undefined } : {}) });
      if (page.done) await lookAtWords(t, (await begunIn(t)).length);
      return { have: await sizeOf(t, soundIn(there)) };
    }
    // it is taken up again when more of it comes (piece): a page that only asks once more, as its answer was lost, begins nothing
    if (before) return { have: before.made.bytes };
    await closeQuiet(t);
    const others = await begunIn(t);
    const now = (await readPage(t)).page;
    if (part === undefined && new Set([...now.parts, ...others].map((x) => x.part)).size >= MAX_PARTS) throw new TalkRefused(`This talk has ${MAX_PARTS} parts, and that is all it can take. Start another talk.`, 409);
    if (others.length >= MAX_COMING && !(await makeWay(t, others))) throw new TalkRefused(`${MAX_COMING} recordings are on their way already. Wait until they are here.`, 409);
    if (!(await hasRoom())) throw new TalkRefused(NO_ROOM, 507);
    await folder(t.dir, INCOMING);
    // on the disk before the page hears of it. The sound's file comes with its first byte
    await writeBegun(t, { take, part: (part as string | undefined) ?? await nextPart(t), ...(part !== undefined ? { again: true as const } : {}), ext, language, at: new Date().toISOString(), ...spare, ...made });
    // the files say that all of it is there: not any more (and so above, for one that was set aside)
    if (now.done) await lookAtWords(t, others.length + 1);
    return { have: 0 };
  });
}

const GONE = 'This recording was never begun here. Begin it again.';
const GAP = 'A piece before this one is missing.';

/** `bytes`: they stand at `offset` in the recording. */
export async function piece(slug: string, id: unknown, offset: number, bytes: Uint8Array): Promise<Have> {
  const take = takeOf(id);
  if (!Number.isSafeInteger(offset) || offset < 0) throw new TalkRefused('A piece has to say where it begins.', 400);
  if (bytes.length > PIECE_BYTES) throw new TalkRefused('That piece is too large (4 MB at most).', 413);
  return withTurn(slug, async (t) => {
    const end = offset + bytes.length;
    let begun = await begunOf(t, take);
    if (!begun) {
      const was = madeOf((await readPage(t)).page, take);
      if (!was) throw new TalkRefused(GONE, 410);
      const have = was.made.bytes;
      if (offset > have) throw new TalkRefused(GAP, 409, { have });
      if (end <= have) return { have };
      begun = await reopen(t, take, was);
    }
    // its page knows what a repair had to guess: it says so when it begins once more
    if (begun.mended) throw new TalkRefused(GONE, 410);
    // from here on the file alone says how much there is
    const file = soundIn(begun);
    const have = await sizeOf(t, file);
    if (offset > have) throw new TalkRefused(GAP, 409, { have });
    if (end <= have) return { have };
    if (end > LIMITS.bytes) throw new TalkRefused(begun.file ? `That file is too large (${PART_BYTES / 1024 / 1024} MB at most).` : 'This part is as long as one can be. End it, and go on with the next.', 413, { have });
    try { await append(t.dir, file, bytes.subarray(have - offset)); } catch (e) {
      // what did get in is good: the page goes on from it
      if ((e as NodeJS.ErrnoException).code === 'ENOSPC') throw new TalkRefused(NO_ROOM, 507, { have: await sizeOf(t, file) });
      throw e;
    }
    return { have: end };
  });
}

/** What the phone did, as its page tells it: numbers and a few short words, and nothing else of what came. A page that tells it wrong loses
 *  nothing but this. */
function seenOf(x: unknown): { seen?: Seen } {
  const s = asRecord(x);
  if (!s) return {};
  const second = (n: unknown): n is number => typeof n === 'number' && Number.isFinite(n) && n >= 0 && n < 1e6;
  const count = (n: unknown): number => (typeof n === 'number' && Number.isSafeInteger(n) && n >= 0 ? n : 0);
  const words = (w: unknown): string => (typeof w === 'string' ? w.replace(/[^\w .:,-]/g, '').slice(0, 60) : '');
  const list = (l: unknown): unknown[] => (Array.isArray(l) ? l.slice(0, 60) : []);
  const spans = (l: unknown): [number, number?][] => list(l).flatMap((p): [number, number?][] => (Array.isArray(p) && second(p[0]) ? [second(p[1]) ? [p[0], p[1]] : [p[0]]] : []));
  const dark = asRecord(s.dark);
  return { seen: {
    by: words(s.by), seconds: second(s.seconds) ? s.seconds : 0, hidden: spans(s.hidden), muted: spans(s.muted), still: spans(s.still),
    lock: list(s.lock).flatMap((p): [number, string][] => (Array.isArray(p) && second(p[0]) ? [[p[0], words(p[1])]] : [])),
    dark: { pieces: count(dark?.pieces), bytes: count(dark?.bytes) }, bytes: count(s.bytes), end: words(s.end),
  } };
}

/** The recording has all of its bytes, and why it ended. */
export async function end(slug: string, input: Record<string, unknown>): Promise<TalkView> {
  const take = takeOf(input.take);
  const { bytes, how } = input;
  if (typeof bytes !== 'number' || !Number.isSafeInteger(bytes) || bytes < 0 || (how !== 'stop' && how !== 'full' && how !== 'cut')) throw new TalkRefused('That is not a recording of this page.', 400);
  return withTurn(slug, async (t) => {
    const b = await begunOf(t, take);
    if (b) {
      const have = await sizeOf(t, soundIn(b));
      if (have < bytes) throw new TalkRefused('Some of it is not here yet.', 409, { have });
      await keep(t, b, { ...(how === 'cut' ? { cut: true as const } : {}), ...seenOf(input.seen) });
      return answerOf(t);
    }
    const { page, text } = await readPage(t);
    const was = madeOf(page, take);
    if (!was) throw new TalkRefused(GONE, 410);
    if (was.made.bytes < bytes) throw new TalkRefused('Some of it is not here yet.', 409, { have: was.made.bytes });
    // closed with all of it, before its end came
    if (was.made.closed) await savePage(t, text, withRecording(page, was.part, { ...ended(was.made, how === 'cut'), ...seenOf(input.seen) }), `${was.made.id}: its end came`);
    return answerOf(t);
  });
}

const ended = (r: Recording, cut: boolean): Recording => ({ ...r, closed: undefined, cut: cut ? true : undefined });
const withRecording = (page: PageFile, p: Part, r: Recording): PageFile =>
  ({ ...page, parts: page.parts.map((x) => (x.part === p.part ? { ...x, counts: takesOver(counting(p), r) ? r.id : p.counts, recordings: x.recordings.map((y) => (y.id === r.id ? over(counting(p), r) : y)) } : x)) });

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

/** Until when no recording is looked at, in any talk: ffprobe did not run, and each try can hold a talk's turn, and the pieces that wait for
 *  it, for 20 seconds. */
const probe = shared('__hhTalkProbe', 1, { until: 0 });
const REST_MS = 60 * 1000;

/** What came becomes a part's recording. */
async function keep(t: Held, b: Begun, how: { cut?: true; closed?: true; seen?: Seen }): Promise<void> {
  const from = soundIn(b);
  const bytes = await sizeOf(t, from);
  // its .json first: sound alone is only looked at again (mend)
  const over = async () => { await remove(t.dir, incoming(`${b.take}.json`)); await discard(t, from); };
  if (!bytes) {
    // of a kept one that was taken up again nothing is missing
    if (madeOf((await readPage(t)).page, b.take)) await over(); else await putAside(t, b);
    if (how.closed) return;
    throw new TalkRefused(`There is no sound in that recording. ${b.file ? 'Share it from Voice Memos again.' : 'Record it again.'}`, 422);
  }
  const { page, text } = await readPage(t);
  const was = madeOf(page, b.take)?.made;
  // the app was stopped when all but the last step was done, or it was taken up again and nothing more came
  if (was && (await sameAs(t, was, from))) { await over(); return; }
  // nothing is known about the recording then, and it stays as it is
  const blind = (why: string) => new TalkRefused(`Not kept yet: ${why}`, 409);
  if (Date.now() < probe.until) throw blind('your Mac could not look at the last one either. It tries again in a minute.');
  const all = b.ext === 'm4a' ? (await read(t.dir, from))! : undefined;
  const whole = all ? wholeUpTo(all) : bytes;
  const source = whole < bytes ? incoming(`${b.take}.whole`) : from;
  if (whole < bytes) await joined(t.dir, [from], source, whole, false);
  let sound;
  try { sound = await soundOf(path.join(t.dir, source), { ...LIMITS, file: b.file }); } catch (e) {
    if (source !== from) await remove(t.dir, source);
    if (!(e instanceof RecordRefused)) throw e;
    if (!e.sound) { probe.until = Date.now() + REST_MS; throw blind(e.message); }
    await putAside(t, b);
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
  const made: Recording = { id, file, take: b.take, seconds: sound.seconds, bytes, at: b.at, language: b.language, ...how, ...(tail ? { tail } : {}), ...(b.spare === undefined ? {} : { spare: b.spare }) };
  await savePage(t, text, withKept(page, b.part, made), `${id}: ${seconds}`);
  if (source !== from) await remove(t.dir, source);
  await over();
}

/** Whether a recording counts in the place of the one that did: the same one with more of it; or a later one that came whole or is
 *  longer, so that a call in the middle does not put ten seconds in the place of ten minutes; and never one the owner called off (`spare`). */
const takesOver = (had: Recording, made: Recording): boolean => had.take === made.take || (!made.spare && made.at >= had.at && (!made.cut || made.seconds > had.seconds));

/** The recording, with the one it takes the place of, so that it can give it back; `out`: that part was left out. */
function over(had: Recording, made: Recording, out?: true): Recording {
  if (had.take === made.take) return { ...made, ...(had.over ? { over: had.over } : {}), ...(had.wasOut ? { wasOut: had.wasOut } : {}) };
  return takesOver(had, made) ? { ...made, over: had.id, ...(out ? { wasOut: out } : {}) } : made;
}
/** The page with a take that is not to count: when it does, the last one before it that may counts again, and the part is left out again if
 *  it was. */
function withSpare(page: PageFile, p: Part, take: string): PageFile {
  const now = counting(p);
  const others = p.recordings.filter((r) => r.take !== take);
  const before = (id: string | undefined): Recording | undefined => { const r = others.find((x) => x.id === id); return r?.spare ? before(r.over) : r; };
  const back = now.take === take ? before(now.over) ?? others.findLast((r) => !r.spare) ?? others.at(-1) : undefined;
  const recordings = p.recordings.map((r) => (r.take === take ? { ...r, spare: true } : r));
  return { ...page, parts: page.parts.map((x) => (x === p ? { ...x, recordings, ...(back ? { counts: back.id, ...(now.wasOut ? { out: true as const } : {}) } : {}) } : x)) };
}

/** The page with one recording more. */
function withKept(page: PageFile, id: string, made: Recording): PageFile {
  const p = page.parts.find((x) => x.part === id);
  const { done, ...rest } = page;
  // what was begun before the owner was done belongs to what they were done with
  const next: PageFile = done && done >= made.at ? page : rest;
  if (!p) return { ...next, parts: [...next.parts, { part: id, counts: made.id, recordings: [made] }].sort((a, b) => numberOf(a.part) - numberOf(b.part)) };
  const had = counting(p);
  const again = had.take !== made.take;
  const counts = takesOver(had, made);
  const { out, ...kept } = p;
  // recorded again, a part that was left out is wanted after all
  return { ...next, parts: next.parts.map((x) => (x === p ? { ...kept, ...(out && !(again && counts) ? { out } : {}), counts: counts ? made.id : p.counts, recordings: [...p.recordings, over(had, made, out)] } : x)) };
}

/** The part's next free name; or that of a file that is there and in no list, when it is this very one (`there`): the app was stopped
 *  before it wrote it down. */
async function freeName(t: Held, part: string, page: PageFile, source: string): Promise<{ id: string; there: boolean }> {
  const listed = new Set(page.parts.flatMap((p) => p.recordings.map((r) => r.id)));
  const files = new Map((await namesIn(t.dir, RECORDINGS)).flatMap((f) => { const m = KEPT.exec(f); return m ? [[m[1], f] as const] : []; }));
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
async function close(t: Held, b: Begun): Promise<boolean> {
  try { await keep(t, b, b.whole ? {} : { cut: true, closed: true }); return true; }
  catch (e) {
    if (!(e instanceof TalkRefused)) throw e;
    const over = e.status === 422 && !(await begunOf(t, b.take));
    // there is no page to say it on: the director reads it
    if (over && b.whole) await noteIn(t, b.take, e.message);
    return over;
  }
}

/** Why one that was handed in is no part, for the director; once. An inbox that can't be written stops nothing else. */
async function noteIn(t: Held, take: string, why: string): Promise<void> {
  const note = path.join(INBOX, `${take}.txt`);
  try { if (!(await statOf(t.dir, note))) await write(t.dir, note, `${why}\n`); } catch (e) { console.warn(`[talk] ${t.slug}: no note in ${INBOX}/: ${e instanceof TalkRefused ? e.message : String((e as NodeJS.ErrnoException).code ?? e)}`); }
}
/** Talks whose inbox can't be read: said once. */
const badInbox = new Set<string>();

/** What talk.py add put into inbox/ is a recording on its way, whose end is there already. Any other name in there is none: half of a copy,
 *  say. The same file once more has the same name, and is no other part. */
async function takeIn(t: Held): Promise<void> {
  const files = await Promise.all((await namesIn(t.dir, INBOX)).filter((f) => HANDED.test(f)).map(async (f) => {
    // a folder or a link that is called like one is none, and stays where it is
    try { const st = await statOf(t.dir, path.join(INBOX, f)); return st ? [{ f, at: st.mtimeMs }] : []; } catch (e) { if (e instanceof TalkRefused) return []; throw e; }
  }));
  // as they were handed in: talk.py add gives each a later time than those before it
  for (const { f } of files.flat().sort((a, b) => a.at - b.at || a.f.localeCompare(b.f))) {
    const [, take, ext] = HANDED.exec(f)!;
    const from = path.join(INBOX, f);
    const { page } = await readPage(t);
    if (madeOf(page, take)) { await discard(t, from); continue; }
    if (page.parts.length >= MAX_PARTS) { await noteIn(t, take, `This talk has ${MAX_PARTS} parts, and that is all it can take.`); continue; }
    await folder(t.dir, INCOMING);
    const b = (await begunOf(t, take)) ?? { take, part: await nextPart(t), ext: ext as SoundKind, language: page.language ?? t.language,
      // the owner stays done: it isn't they who added it
      at: page.done ?? new Date().toISOString(), file: true as const, whole: true as const };
    // its .json first: without its sound it is one on its way, and the sound comes at the next look
    await writeBegun(t, b);
    await discard(t, soundIn(b));
    await rename(t.dir, from, soundIn(b));
    await remove(t.dir, path.join(INBOX, `${take}.txt`));
  }
}

/** Closes what is on its way and has been quiet for `quietMs`: 0 for all of it, when the owner is done. */
async function closeQuiet(t: Held, quietMs = QUIET_MS): Promise<void> {
  // the page and what is on its way have nothing to do with a bad inbox
  try { await takeIn(t); badInbox.delete(t.slug); } catch (e) {
    if (!badInbox.has(t.slug)) console.warn(`[talk] ${t.slug}: nothing is taken in from ${INBOX}/: ${e instanceof TalkRefused ? e.message : String((e as NodeJS.ErrnoException).code ?? e)}`);
    badInbox.add(t.slug);
  }
  if (!(await namesIn(t.dir, INCOMING)).length) return;
  await mend(t);
  for (const b of await begunIn(t)) if (!quietMs || b.whole || Date.now() - (await lastPiece(t, b)) >= quietMs) await close(t, b);
}

/** A place for one more: the first begun that is silent is closed. If its page is still there, it goes on where it was. */
async function makeWay(t: Held, others: Begun[]): Promise<boolean> {
  for (const b of others) if (Date.now() - (await lastPiece(t, b)) >= SILENT_MS && (await close(t, b))) return true;
  return false;
}

/** Every talk, for recordings that nobody ended and parts that nobody wrote down: the page was closed, or the app was not running. */
export async function lookAfterTalks(): Promise<void> {
  for (const slug of await talkSlugs()) {
    try {
      await withTurn(slug, async (t) => {
        await tidy(t.dir);
        for (const f of await namesIn(t.dir, ASIDE)) await discard(t, path.join(ASIDE, f));
        await closeQuiet(t);
        await lookAtWords(t, (await comingIn(t)).length);
      });
    }
    catch (e) { if (!(e instanceof TalkRefused)) console.error(`[talk] ${slug}:`, e); }
  }
}

/** A recording's file, by its id: where it really is. */
export async function soundFile(slug: string, id: string): Promise<string> {
  const t = await openTalk(slug);
  const r = (await readPage(t)).page.parts.flatMap((p) => p.recordings).find((x) => x.id === id);
  const real = r && (path.dirname(r.file) === RECORDINGS && KEPT.test(path.basename(r.file))) ? await realOf(t.dir, r.file) : undefined;
  if (!real) throw new TalkRefused('There is no such recording.', 404);
  return real;
}
