// A talk is written down on this Mac by the studio's talk.py, one recording at a time for the whole app, after what the record page
// waits for (record/queue.ts). Which one is next is worked out from the files at each look: after a recording has come, after a press,
// when the app starts, and once a minute. So nothing has to be remembered: a run that went on while the app was stopped is found by its
// process number, and one that died is begun again. Its words are never in the app's log.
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
  // what stopped a part stands in it, too: the director reads that and not the page
  const stopped = parts.flatMap((p): [string, string][] => (p.state === 'failed' && !p.out ? [[p.id, p.why ?? '']] : []));
  const unsaid = stopped.some(([id, why]) => made?.parts.get(id)?.why !== why);
  if (made?.of !== pageOf(page) || unsaid || (settled && made.complete !== isComplete(!!page.done, parts, coming))) void write(t, stopped).catch((e: unknown) => console.error(`[talk] ${t.slug}:`, e));
}

/** The transcript, once more. Two asked for at once are one: talk.py reads the files as they are when it runs. */
async function write(t: Talk, stopped: [string, string][]): Promise<void> {
  if (now.writing.has(t.slug)) return;
  now.writing.add(t.slug);
  const got = await voiceTool(studio(), 'talk.py', ['write', '--talk', t.slug, ...stopped.flatMap(([id, why]) => ['--stopped', id, why])], 60_000);
  if ('out' in got) { now.writing.delete(t.slug); return; }
  console.error(`[talk] ${t.slug}: no transcript: ${got.why}`);
  // a page that looks every second or two does not start it as often
  setTimeout(() => now.writing.delete(t.slug), 60_000).unref();
}

async function hear(t: Talk, r: Recording, key: string): Promise<void> {
  try {
    // it is long since it was asked for: does it still count, in this language, and is nobody at it?
    const { page } = await readPage(t);
    const still = page.parts.find((p) => !p.out && counting(p).id === r.id && counting(p).language === r.language);
    if (!still || (await wordsOf(t, r, await readTranscript(t))).state !== 'waits' || (await anyRuns())) return;
    const again = now.again.delete(key);
    const got = await voiceTool(studio(), 'talk.py', ['hear', '--talk', t.slug, '--take', r.id, ...(again ? ['--again'] : [])], limitMs(r));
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
