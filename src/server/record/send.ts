// Send, on a film's record page: the owner's recordings go into the film, on this Mac and with nothing paid or asked for.
//   1. send() writes what is sent, voices/record/submitted-<n>.json, and answers at once. One submission of a film at a time.
//   2. file() goes on behind it: pick.py --own for a character who is newly the owner's, then the studio's record_page.py file, which
//      hands each recording to own_voice.py and writes filed-<n>.json line by line.
//   3. tellLast() lets Alma know, when the film is hers to go on with, and page.json keeps that she was told. One that was not (the
//      app stopped meanwhile, or she could not be reached) is told when the page is next looked at. A film whose list says `director` is somebody else's: they read
//      filed-<n>.json, and Alma hears only of what has to be mended on this Mac.
// own_voice.py loads voices/spec.py, the film's own Python, which no other press in the app runs. So: only here, never when the
// page opens or a recording comes up; only while script.md and spec.py are byte for byte those the list was made from (asked
// here, and by the tool again before each line); without the server's keys (childEnv) and with a time limit.
// Send approves nothing and pays nothing. A character set to an AI voice is only told: Alma quotes it, and the price card is the
// owner's, as ever.
import { execFile } from 'node:child_process';
import path from 'node:path';
import { defuse } from '@/lib/defuse';
import { personOf } from '@/lib/person';
import { runVoicePick } from '../actions/pick';
import type { FilmTarget } from '../actions/film';
import { Writer } from '../actions/writes';
import { childEnv } from '../childEnv';
import { pythonBin } from '../config';
import { pokeFilm } from '../films/watcher';
import { readJson } from '../library/sources';
import { isOld, RecordRefused, type List } from './sheet';
import { DIR, inTurn, now, readFor, readRecord, recordView, SENDABLE, type Filed, type RecordView, type Submission } from './state';

const TOOL = path.join('tools', 'voices', 'record_page.py');
/** The tool stops a line by itself after 300 s; this is for a tool that hangs. */
const limitMs = (lines: number): number => (60 + 330 * lines) * 1000;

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
    const lines = mine.filter((l) => SENDABLE.includes(l.step)).map((l) => {
      const take = page.lines[l.id];
      // words of theirs that the script has now are the script's
      return { line: l.id, character: l.character, recording: take.file, words: l.words, ...(take.answer && !l.yours ? { answer: take.answer, ...(take.answer === 'mine' ? { heard: take.check?.heard } : {}) } : {}) };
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
    void file(film, list, sub).catch((e: unknown) => console.error(`[record page] ${slug}, submission ${n}:`, e)).finally(() => { now.jobs.delete(slug); pokeFilm(slug); void tellLast(slug); });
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
  await new Promise<void>((done) => {
    execFile(pythonBin(), [path.join(film.repo, TOOL), 'file', '--film', film.dir, '--submission', String(sub.submission)],
      { cwd: film.repo, env: childEnv({ PYTHONDONTWRITEBYTECODE: '1' }), timeout: limitMs(sub.lines.length), maxBuffer: 4 << 20 },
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

/** Tells of every submission that is over and was not told yet, oldest first, and writes down that it was. Nothing for one that is
 *  still being filed, and nothing when there is nothing to tell. */
export async function tellLast(slug: string): Promise<void> {
  if (now.telling.has(slug)) return;
  now.telling.add(slug);
  try {
    const { film, list, page, sent } = await readRecord(slug);
    const due = sent.filter((s) => s.submission > (page.told ?? 0));
    for (const s of due) {
      if (!list || s.running || now.jobs.has(slug)) return;
      const before = new Set(sent.findLast((x) => x.submission < s.submission)?.ai);
      const message = messageFor(list, s, s.filed, s, s.ai.filter((id) => !before.has(id)));
      if (message) { const { sendToAlma } = await import('../claude/thread'); await sendToAlma(film.slug, message); }
      await inTurn(slug, async () => { const r = await readRecord(slug); await r.save({ ...r.page, told: s.submission }, `submission ${s.submission}: told`); });
    }
    now.unheard.delete(slug);
  } catch (e) {
    now.unheard.add(slug);
    console.error(`[record page] ${slug}: Alma did not hear of the last lines:`, e);
  } finally {
    now.telling.delete(slug);
  }
}
