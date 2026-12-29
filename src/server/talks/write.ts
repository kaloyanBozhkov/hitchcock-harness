// A talk is written down on this Mac by the studio's talk.py, one recording at a time for the whole app, after what the record page
// waits for (record/queue.ts). Which one is next is worked out from the files at each look: after a recording has come, after a press,
// when the app starts, and once a minute. So nothing has to be remembered: a run that went on while the app was stopped is found by its
// process number, and one that died is begun again. Its words are never in the app's log.
import type { TalkPart } from '@/lib/talk';
import { harnessConfig } from '../config';
import { inQueue, RANK, voiceTool } from '../record/queue';
import { TalkRefused } from './files';
import { counting, isComplete, openTalk, partsOf, readPage, talkSlugs, type Held, type Recording, type Talk } from './store';
import { canWrite, hearingOf, keyOf, now, pageOf, readTranscript, wordsOf, writes } from './words';

const studio = () => ({ repo: harnessConfig().filmRepo });

/** talk.py stops itself; this is for one that does not: an hour for a model, 5 minutes, and twice the recording. */
const limitMs = (r: Recording): number => (3600 + 360 + 2 * r.seconds) * 1000;
/** talk.py: another run has this recording. */
const TAKEN = 75;

/** Has whatever is missing of a talk written down, behind the talk's turn, which is only had to read what there is: a piece never waits for
 *  Whisper, nor for the transcript. `coming`: how many recordings are on their way. */
export async function lookAtWords(t: Held, coming: number): Promise<void> {
  if (!(await canWrite())) return;
  const { page } = await readPage(t);
  if (!page.parts.length) return;
  const parts = await partsOf(t, page);
  for (const p of page.parts) {
    const r = counting(p);
    if (p.out || parts.find((x) => x.part === p.part)?.state !== 'waits') continue;
    const key = keyOf(t, r);
    if (now.wanted.has(key)) continue;
    now.wanted.add(key);
    inQueue(() => hear(t, r, key), RANK.talk);
  }
  const made = await readTranscript(t);
  // while a part is being written its run makes the transcript in the end
  const settled = !parts.some((p) => p.state === 'waits' || p.state === 'writing');
  const unsaid = stoppedIn(parts).some(([id, why]) => made?.parts.get(id)?.why !== why);
  if (made?.of !== pageOf(page) || unsaid || (settled && made.complete !== isComplete(!!page.done, parts, coming))) {
    // it did not work just now, and a page looks every second or two. While one is made, one more comes after it: that one may have read the
    // files before this change, and there may be no other look for a while
    if (Date.now() - (now.tried.get(t.slug) ?? 0) < 60_000) return;
    void write(t).catch((e: unknown) => console.error(`[talk] ${t.slug}:`, e));
  }
}

/** What stopped a part stands in the transcript, too: the director reads that and not the page. */
const stoppedIn = (parts: TalkPart[]): [string, string][] => parts.flatMap((p) => (p.state === 'failed' && !p.out ? [[p.id, p.why ?? '']] : []));

/** The transcript with what the owner has just put right, for an answer that waits for it: without the talk's turn, so that nothing else
 *  waits, too. False when it could not be made: what was put right is safe in page.json, and a later look makes it. */
export async function writeNow(t: Talk): Promise<boolean> {
  const { page } = await readPage(t);
  if (await canWrite()) await write(t);
  return ((await readTranscript(t))?.rev ?? -1) >= page.rev;
}

/** The transcript, once more, from what is there when its turn comes. One at a time; whoever asks while one is made gets the next, which has
 *  what they changed. Resolves when that
 *  is there, or could not be made (the log says why). */
function write(t: Talk): Promise<void> {
  const waits = now.next.get(t.slug);
  if (waits) return waits;
  const before = now.writing.get(t.slug);
  const mine = (async () => {
    await before?.catch(() => undefined);
    now.next.delete(t.slug);
    const run = (async () => {
      const stopped = stoppedIn(await partsOf(t, (await readPage(t)).page));
      const got = await voiceTool(studio(), 'talk.py', ['write', '--talk', t.slug, ...stopped.flatMap(([id, why]) => ['--stopped', id, why])], 60_000);
      if ('why' in got) { console.error(`[talk] ${t.slug}: no transcript: ${got.why}`); now.tried.set(t.slug, Date.now()); } else now.tried.delete(t.slug);
    })();
    now.writing.set(t.slug, run);
    try { await run; } finally { if (now.writing.get(t.slug) === run) now.writing.delete(t.slug); }
  })();
  now.next.set(t.slug, mine);
  return mine;
}

async function hear(t: Talk, r: Recording, key: string): Promise<void> {
  try {
    // it is long since it was asked for: does it still count, in this language, and is nobody at it?
    const { page } = await readPage(t);
    const still = page.parts.find((p) => !p.out && counting(p).id === r.id && counting(p).language === r.language);
    if (!still || (await wordsOf(t, r, await readTranscript(t))).state !== 'waits' || (await anyRuns())) return;
    const again = now.again.has(key);
    const got = await voiceTool(studio(), 'talk.py', ['hear', '--talk', t.slug, '--take', r.id, ...(again ? ['--again'] : [])], limitMs(r));
    // Try again holds until the tool is through: before it says something itself, a look would find what stopped it the last time, and the
    // page would stop looking. And when a run of the app before this one was still ending, it is not lost with that
    if (again && !('why' in got && got.code === TAKEN)) now.again.delete(key);
    if ('why' in got && got.code !== TAKEN) {
      const after = (await wordsOf(t, r, await readTranscript(t))).state;
      // one that was killed had no time to say it
      const saysWhy = !!(await hearingOf(t, r))?.failed;
      console.error(`[talk] ${t.slug}: ${r.id} (${Math.round(r.seconds)} s) was not written down (${got.code === undefined ? got.why : `exit ${got.code}`})${saysWhy ? `; recordings/${r.id}.hearing.json has why` : ''}`);
      // it said nothing itself, so no look would know, and each would try again
      if (after === 'waits' && got.code !== undefined) now.broken.set(key, 'Your Mac could not begin to write it down.');
    }
  } catch (e) {
    if (!(e instanceof TalkRefused)) throw e;
  } finally { now.wanted.delete(key); }
}

/** One run at a time, also after a restart: one that the app before this one began may still be at it, in any talk. */
async function anyRuns(): Promise<boolean> {
  const all = await Promise.all((await talkSlugs()).map(async (slug) => { try { const t = await openTalk(slug); return await writes(t, (await readPage(t)).page); } catch { return false; } }));
  return all.includes(true);
}

/** Try again, or once more though it is there. */
export async function writeAgain(t: Held, part: string): Promise<void> {
  const p = (await readPage(t)).page.parts.find((x) => x.part === part);
  if (!p) return;
  const key = keyOf(t, counting(p));
  now.broken.delete(key);
  now.again.add(key);
}
