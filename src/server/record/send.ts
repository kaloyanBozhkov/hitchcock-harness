// Send, on a film's record page: the owner's recordings go into the film, on this Mac and with nothing paid or asked for.
//   1. send() writes what is sent, voices/record/submitted-<n>.json, and answers at once. One submission of a film at a time.
//   2. file() goes on behind it: pick.py --own for a character who is newly the owner's, then the studio's record_page.py file, which
//      hands each recording to own_voice.py and writes filed-<n>.json line by line.
//   3. tellLast() lets Alma know, when the film is hers to go on with, and page.json keeps that she was told. One that was not (the
//      app stopped meanwhile, or she could not be reached) is told when the app starts, or when the page is next looked at. A film whose list says `director` is somebody else's: they read
//      filed-<n>.json, and Alma hears only of what has to be mended on this Mac.
// own_voice.py loads voices/spec.py, the film's own Python, which only one other press in the app runs (a new sound for a line that is
// in the film: hear.ts, under the same rules). So: only here, never when the
// page opens or a recording comes up; only while script.md and spec.py are byte for byte those the list was made from (asked
// here, and by the tool again before each line); without the server's keys (childEnv) and with a time limit.
// Send approves nothing and pays nothing. A character set to an AI voice is only told: Alma quotes it, and the price card is the
// owner's, as ever.
import { execFile } from 'node:child_process';
import { promises as fs } from 'node:fs';
import path from 'node:path';
import { defuse } from '@/lib/defuse';
import { personOf } from '@/lib/person';
import { runVoicePick } from '../actions/pick';
import type { FilmTarget } from '../actions/film';
import { isDir, Writer } from '../actions/writes';
import { childEnv } from '../childEnv';
import { harnessConfig, pythonBin } from '../config';
import { pokeFilm } from '../films/watcher';
import { readJson } from '../library/sources';
import { readChoices } from './hear';
import { isOld, RecordRefused, type List } from './sheet';
import { DIR, inTurn, now, readFor, readRecord, recordView, SENDABLE, type Filed, type RecordView, type Submission } from './state';

const TOOL = path.join('tools', 'voices', 'record_page.py');
/** The tool stops a line by itself after 300 s, 1800 more for one in a voice of the voice box, and waits as long at most for
 *  another run that writes the film's lines; this is for a tool that hangs. */
const limitMs = (lines: { character: string }[], voices: Record<string, string> = {}): number => lines.reduce((s, l) => s + 330 + 1800 + (voices[l.character] ? 1800 : 0), 60) * 1000;

export function send(slug: string, input: { rev?: unknown }): Promise<RecordView> {
  return inTurn(slug, async () => {
    const { film, list, page, sent, save } = await readFor(slug, input.rev);
    if (now.jobs.has(slug) || sent.some((s) => s.running)) throw new RecordRefused('Still filing the last ones. Send again in a moment.', 409);
    if (await isOld(film, list)) throw new RecordRefused('Not sent. The script changed since this list was made. Your recordings are kept: send them when the new list is here.', 409, true);
    const sheet = (await recordView(slug)).sheet!;
    const own = new Set(sheet.characters.filter((c) => c.own).map((c) => c.id));
    const mine = sheet.scenes.flatMap((s) => s.lines.map((l, i) => ({ ...l, where: `${s.label.replace(/^S(?=\d)/, 'Scene ')}, line ${i + 1}` }))).filter((l) => own.has(l.character));
    const asked = mine.filter((l) => l.step === 'words');
    if (asked.length) throw new RecordRefused(`Not sent. Answer first what you said differently: ${asked.map((l) => l.where).join('; ')}.`, 409, true);
    if (mine.some((l) => l.step === 'listening')) throw new RecordRefused('Not sent. Your Mac is still listening to the last recording. Send again in a moment.', 409, true);
    // (a cut out of the talk gives way to what the owner recorded, also when that came through the chat a moment ago)
    const { page: last } = await readRecord(slug);
    const lines = mine.filter((l) => SENDABLE.includes(l.step) && last.lines[l.id]?.file === page.lines[l.id].file).map((l) => {
      const take = page.lines[l.id];
      // words of theirs that the script has now are the script's
      return { line: l.id, character: l.character, recording: take.file, words: l.words, ...(take.answer && !l.yours ? { answer: take.answer, heard: take.check?.heard } : {}) };
    });
    if (!lines.length && !sheet.characters.some((c) => c.untold)) throw new RecordRefused('There is nothing new to send.', 409, true);
    // everyone who is to have an AI voice, those told before too: the last submission says how it is
    const before = new Set(sent.at(-1)?.ai);
    const ai = [...new Set(sheet.characters.filter((c) => !c.own && (c.untold || before.has(personOf(c.id)))).map((c) => personOf(c.id)))];
    const n = (sent.at(-1)?.submission ?? 0) + 1;
    const sub: Submission = { version: 1, submission: n, at: new Date().toISOString(), goes_on: list.goesOn, sums: list.sums, ai, lines };
    await new Writer('record page', film.show).writeNew(path.join(film.dir, DIR, `submitted-${n}.json`), `${JSON.stringify(sub, null, 1)}\n`, `${lines.length} lines sent`);
    now.jobs.set(slug, n);
    try {
      await save({ ...page, rev: page.rev + 1 }, `sent, submission ${n}`);   // a second press of the same page is refused by it
    } catch (e) {
      now.jobs.delete(slug);
      throw e;
    }
    void file(film, list, sub).catch((e: unknown) => console.error(`[record page] ${slug}, submission ${n}:`, e)).finally(() => { now.jobs.delete(slug); pokeFilm(slug); void tellLast(slug, true); });
    return recordView(slug);
  });
}

async function file(film: FilmTarget, list: List, sub: Submission): Promise<void> {
  const w = new Writer('record page', film.show);
  const cast = ((await readJson(path.join(film.dir, 'voices', 'cast.json'))) ?? {}) as Record<string, { voice_type?: string } | undefined>;
  for (const cid of new Set(sub.lines.map((l) => l.character))) {
    if (cast[cid]?.voice_type === 'own') continue;
    // one that could not be marked has its lines refused by own_voice.py, which says so for each
    await runVoicePick(film, w, [cid, '--own', '--name', list.characters.find((c) => c.id === cid)?.name ?? cid, '--note', `The user, ${sub.at.slice(0, 10)}, on the record page: "My voice"`]).catch((e: unknown) => console.error(`[record page] ${film.slug}, ${cid}:`, e));
  }
  await w.ran(`${TOOL} file --submission ${sub.submission}`, film.show(path.join(film.dir, DIR)));
  const { voices } = await readChoices(film);
  await new Promise<void>((done) => {
    execFile(pythonBin(), [path.join(film.repo, TOOL), 'file', '--film', film.dir, '--submission', String(sub.submission)],
      { cwd: film.repo, env: childEnv({ PYTHONDONTWRITEBYTECODE: '1' }), timeout: limitMs(sub.lines, voices), maxBuffer: 4 << 20 },
      (err, _out, stderr) => { if (err && err.code !== 1) console.error(`[record page] ${film.slug}, submission ${sub.submission}: ${stderr.trim().split('\n').at(-1) || err.message}`); done(); });
  });
}

/** What the film's Alma hears once the lines are filed; undefined when there is nothing for her to do. */
export function messageFor(list: List, sub: Submission, filed: Filed[], { missing, sounds }: { missing: string[]; sounds: string[] }, newly: string[]): string | undefined {
  const name = (id: string) => list.characters.find((c) => c.id === id)?.name ?? id;
  const of = (state: string) => filed.filter((f) => f.state === state);
  const done = of('in').map((f) => f.line);
  const failed = [...of('failed').map((f) => `${f.line} (${f.why ?? 'no word why'})`), ...sub.lines.filter((l) => !filed.some((f) => f.line === l.line)).map((l) => `${l.line} (the filing stopped before it)`)];
  const toRecord = missing.filter((l) => !failed.some((f) => f.startsWith(`${l} (`)));
  const where = `${DIR}/filed-${sub.submission}.json`;
  const tag = (inFilm: number) => `<harness-action kind="lines-recorded" count="${inFilm}" sent="${sub.lines.length}"/>`;
  const mend = failed.length ? `These could not be put in: ${failed.join('; ')}. Their recordings are safe in audio/own/ and the page has Try again: put right what stopped them, then tell the user to press it. ` : '';
  if (sub.goes_on === 'director') return failed.length ? `${tag(done.length)} ${defuse(`The user sent lines from the record page. ${mend}Only that is yours: the director goes on with this film, not you. ${where} has the rest.`)}` : undefined;
  const at = (f: Filed) => Object.entries(f.at ?? {}).map(([file, n]) => `${file} line ${n}`).join(' and ');
  const mine = of('mine').map((f) => `${f.line}: “${f.heard}” instead of “${f.script}”${at(f) && ` (${at(f)})`}, own_voice.py ${f.recording} --lines ${f.line}`);
  const words = of('words').map((f) => `${f.line}: the script says “${f.script}”, they said “${f.heard}”`);
  return `${tag(done.length)} ${defuse(
    `${sub.lines.length ? `The user recorded lines on the record page and sent them; the app has filed them (${where} has each one's file, length, and first and last word). ` : 'The user chose who speaks on the record page, and sent that choice; no recording came with it. '}` +
    `${done.length ? `In the film: ${done.join(', ')}. ` : ''}` +
    `${words.length ? `Said in other words, so not used: ${words.join('; ')}. The page shows them both versions and asks what they want; change the script only when they say so. ` : ''}` +
    `${mine.length ? `Their own words are to stand, and that is their yes to these words, for these lines alone: ${mine.join('; ')}. Put them into both files (script.md as a new version), run record_page.py make, then hand the same recording in with own_voice.py as given. Never ask for it to be recorded again. ` : ''}` +
    `${of('nothing').length ? `Nothing was heard in: ${of('nothing').map((f) => f.line).join(', ')}. The page asks for them again. ` : ''}${mend}` +
    `${newly.length ? `They want an AI voice for ${newly.map((id) => `${name(id)} (${id})`).join(' and ')}: nothing was quoted or paid. Go on as the recipe says for a character without a voice, with the price on its card first. ` : ''}` +
    `${sounds.length ? `Only a sound, which the page cannot record, and still to be made: ${sounds.map((id) => `${id} “${list.scenes.flatMap((s) => s.lines).find((l) => l.id === id)?.read ?? ''}”`).join(', ')}. Ask the user how they want it; it holds up nothing else. ` : ''}` +
    `${toRecord.length ? `Still to record: ${toRecord.join(', ')}. Wait for them before you time their scenes.` : done.length && !failed.length && !mine.length && !words.length ? 'Every line of theirs is in. Go on: the scenes’ times from the lines, then the rough clip (take.py --look), and say when it is there.' : ''}`)}`.trim();
}

/** After telling Alma did not work, looks at the page leave her alone for a minute, and for twice as long each time after, up to
 *  ten: every try is one more copy of the message in her thread. */
const againMs = (tries: number): number => Math.min(10, 2 ** (tries - 1)) * 60_000;

/** Tells of every submission that is over and that she has not heard of, oldest first. It is written down before (`telling`) and
 *  again once the message has left her queue (`told`), since the queue is only in memory: an app that finds a `telling` it did
 *  not begin tells it again. So she hears of each at least once, and twice at worst. When it cannot be written down before,
 *  nothing is sent; when she could not be reached, a later look tries again (againMs; `atOnce`:
 *  something new was filed). */
export async function tellLast(slug: string, atOnce = false): Promise<void> {
  if (now.telling.has(slug) || !atOnce && Date.now() < (now.unheard.get(slug)?.until ?? 0)) return;
  now.telling.add(slug);
  const note = (change: { told?: number; telling?: number }, words: string) => inTurn(slug, async () => { const { page, save } = await readRecord(slug); await save({ ...page, telling: undefined, ...change }, words); });
  try {
    for (;;) {
      const { film, list, page, sent } = await readRecord(slug);
      const heard = Math.max(page.told ?? 0, now.heard.get(slug) ?? 0);
      const s = sent.find((x) => x.submission > heard);
      if (heard > (page.told ?? 0)) await note({ told: heard }, `submission ${heard}: told`);
      if (!s || !list || s.running || now.jobs.has(slug)) break;
      const n = s.submission;
      const before = new Set(sent.findLast((x) => x.submission < n)?.ai);
      const message = messageFor(list, s, s.filed, s, s.ai.filter((id) => !before.has(id)));
      if (message) {
        if (page.telling !== n) await note({ telling: n }, `submission ${n}: being told`);
        const { sendAndSee } = await import('../claude/thread');
        if (!(await sendAndSee(film.slug, message, `record-page-${slug}-${n}`))) throw new Error('the message did not leave her queue');
      }
      now.heard.set(slug, n);
    }
    now.unheard.delete(slug);
  } catch (e) {
    const tries = (now.unheard.get(slug)?.tries ?? 0) + 1;
    now.unheard.set(slug, { tries, until: Date.now() + againMs(tries) });
    console.error(`[record page] ${slug}: Alma may not have heard of the last lines:`, e);
  } finally {
    now.telling.delete(slug);
  }
}

/** Once when the app starts: what was filed, or cut off, while it was away. */
export async function tellAll(): Promise<void> {
  const films = path.join(harnessConfig().filmRepo, 'assets', 'films');
  for (const slug of await fs.readdir(films).catch(() => [] as string[])) if (await isDir(path.join(films, slug, DIR))) void tellLast(slug);
}
