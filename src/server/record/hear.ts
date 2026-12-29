// How the owner's recordings sound in the film (#225): as recorded, clean or studio, the three edits of the studio's
// tools/voices/polish.py. The choice is <film>/voices/polish.json, {"C01": "studio", "V05": "raw"}: a line's own first, then its
// character's, then clean. record.py goes by it when a line is built, so it holds for what is sent later too.
//   hearLine()   a recording before and after that edit, equally loud, made by polish.py preview: the function that makes the film's
//                line, so what is heard is what the film gets. It keeps the two files in the app's harness folder. What was
//                made is remembered here only; an app that started again asks once more, and gets them from there.
//                A character can speak in a voice of the voice box (#223, voices.ts; {"C01": {"how": "studio", "voice": "warm-girl"}}): then the
//                same with the owner's own voice comes first, in seconds, and the other voice after it, which can take a minute.
//   buildAgain() a line that is in the film already, with the edit chosen since. It runs record.py, which loads the film's own
//                spec.py: so only for a press, never for a look, and only while spec.py is the one the list was made from.
// Without any of it the page works as before: Listen plays the recording as it came.
import path from 'node:path';
import type { FilmTarget } from '../actions/film';
import { Writer } from '../actions/writes';
import { harnessConfig } from '../config';
import { asNumber, asRecord, asString, exists, readText } from '../films/util';
import { pokeFilm } from '../films/watcher';
import { inQueue, RANK, voiceTool } from './queue';
import { shared } from './shared';
import { RecordRefused } from './sheet';

export const HOWS = ['raw', 'clean', 'studio'] as const;
export type How = (typeof HOWS)[number];
export const isHow = (x: unknown): x is How => HOWS.includes(x as How);
const DEFAULT: How = 'clean';

/** `rating` and `words`: is the recording good enough, in a sentence for who made it. */
export type LineSound = { state: 'preparing' | 'failed' } | { state: 'ready'; before: string; after: string; seconds: number; rating: 'good' | 'fine' | 'again'; words: string; /** What the edit did, in words. */ did: string[];
  /** `after` has the owner's own voice as yet: the one chosen is being made … */ making?: true; /** … or it could not be made, or said other words (`came`), as the film would get it. */ voiceless?: true; came?: string; /** Nobody checked the words it says in that voice. */ unheard?: true };

const MAKE_MS = 120_000;
/** The voice box waits its turn, loads a gigabyte and says the line; the tool gives a line 15 minutes, and most take one or less. */
const VOICE_MS = 20 * 60_000;
/** A sound that could not be made is tried again after this long, at the next look. */
const AGAIN_MS = 5 * 60_000;
/** `heard`: with the words Whisper heard, by which a tap on Stop is told from a last short word. */
type Building = { more: boolean; /** Lines whose own Try again was pressed. */ once: Set<string>; /** The one being said in another voice now. */ now?: { line: string; stop: AbortController } };
type Made = { sound: LineSound; key?: string; at: number; heard?: boolean };
/** `wanted`: the last one asked for of each line. */
const now = shared('__hhRecordHear', 4, { made: new Map<string, Made>(), wanted: new Map<string, string>(), building: new Map<string, Building>(), /** Films for which a choice is being written down, whose lines are built right after. */ choosing: new Set<string>(), /** What says a line in another voice now, by whose line it is. */ saying: new Map<string, { id: string; stop: AbortController }>() });

// ---- the choice

export interface Choices { hows: Record<string, How>; /** The voice box's voice a character's lines are said in; none for the person's own. */ voices?: Record<string, string>; text?: string; /** The file does not read. It holds somebody's choices, so nothing is written over it. */ broken?: true }
const file = (film: FilmTarget): string => path.join(film.dir, 'voices', 'polish.json');

/** voices/polish.json as polish.py reads it. */
export async function readChoices(film: FilmTarget): Promise<Choices> {
  const text = await readText(file(film));
  if (text === undefined) return { hows: {} };
  try {
    const got = asRecord(JSON.parse(text));
    const both = Object.entries(got ?? {}).map(([k, v]) => [k, asRecord(v) ?? { how: v }] as const);
    const hows = both.filter(([, v]) => 'how' in v).map(([k, { how }]) => [k, typeof how === 'string' ? how.toLowerCase() : how] as const);
    const voices = both.filter(([, v]) => 'voice' in v).map(([k, v]) => [k, v.voice] as const);
    const known = both.every(([, v]) => Object.keys(v).length > 0 && Object.keys(v).every((k) => k === 'how' || k === 'voice'));
    if (got && known && voices.every(([k]) => /^C\d/.test(k)) && hows.every(([, v]) => isHow(v)) && voices.every(([, v]) => typeof v === 'string')) return { hows: Object.fromEntries(hows) as Record<string, How>, voices: Object.fromEntries(voices.filter(([, v]) => v)) as Record<string, string>, text };
  } catch { /* said by the page */ }
  return { hows: {}, text, broken: true };
}

export const chosen = ({ hows }: Choices, line: string, character: string): How | undefined => hows[line] ?? hows[character];
export const howOf = (c: Choices, line: string, character: string): How => chosen(c, line, character) ?? DEFAULT;

/** How a line in the film was built. `as`: the voice it was to be in; `came`: the words that came out in it, which were others; `failed`: it could
 *  not be made. Either way the line has the owner's own voice. `kept`: the edit it could not be built with, and the
 *  words that came out then, if any did: it is the line from before, in its voice. `unheard`: nobody checked the words it says in that voice. */
export interface Edit { how: How; as?: string; came?: string; failed?: true; kept?: { how: How; came?: string }; unheard?: true }
/** Whether a line is in the film with another edit, or in another voice, than it is to have (record.py wanted()). `edit`: the one it
 *  was built with; none for a line from before there was a choice, which stays as it is until somebody chooses. */
export const differs = (c: Choices, line: string, character: string, edit: Edit | undefined): boolean => (chosen(c, line, character) ?? (edit && DEFAULT)) !== edit?.how || c.voices?.[character] !== edit?.as;

export async function saveChoices(film: FilmTarget, { text, broken, voices: had = {} }: Choices, hows: Record<string, How>, note: string, voices = had): Promise<void> {
  if (broken) throw new RecordRefused('How your lines sound can’t be changed: the file with the choices is broken. Tell Alma, or whoever gave you the link.', 409);
  const w = new Writer('record page', film.show);
  const both = { ...hows, ...Object.fromEntries(Object.entries(voices).map(([k, voice]) => [k, { ...(hows[k] && { how: hows[k] }), voice }])) };
  const next = `${JSON.stringify(Object.fromEntries(Object.entries(both).sort(([a], [b]) => a.localeCompare(b, 'en'))), null, 1)}\n`;
  if (text === undefined) await w.writeNew(file(film), next, note);
  else if (text !== next) await w.replaceWhole(file(film), text, next, note);
}

// ---- before and after

const previews = (): string => path.join(harnessConfig().harnessDir, 'voice-previews');
const KEY = /^[0-9a-f]{20}$/;
const previewFile = (key: string, name: string): string | undefined => (KEY.test(key) && (name === 'before.wav' || name === 'after.wav') ? path.join(previews(), key, name) : undefined);
/** A sound the page of this film plays, by the name hearLine() gave it; undefined for any other, and for another film's. */
export async function previewOf(film: FilmTarget, key: string, name: string): Promise<string | undefined> {
  const file = previewFile(key, name);
  if (!file) return undefined;
  try { return asRecord(JSON.parse((await readText(path.join(path.dirname(file), 'preview.json'))) ?? ''))?.film === film.slug ? file : undefined; } catch { return undefined; }
}

/** The script's words, and their language: a line said in another voice is checked against them. */
interface Said { words: string; language?: string }

/** A line's recording before and after its edit: there, or being made from now on. `heard`: it was listened to. One made before
 *  that is made again behind the page, which goes on with the one it has unless the length is another now. `as`: the voice box's voice. */
export async function hearLine(film: FilmTarget, line: string, take: string, { how, as, ...line_ }: Pick<Edit, 'how' | 'as'> & Said, heard: boolean, newest = false): Promise<LineSound> {
  const id = `${path.join(film.dir, take)} ${how}${as ? ` ${as}` : ''}`;
  const whose = `${film.dir} ${line}`;
  now.wanted.set(whose, id);
  const saying = now.saying.get(whose);
  if (saying && saying.id !== id) saying.stop.abort();                      // another recording, edit or voice is wanted now
  const had = now.made.get(id);
  const gone = had?.key !== undefined && !(await exists(path.join(previews(), had.key, 'after.wav')));
  // (a voice that could not be made is tried again only for a press: it can take minutes to fail)
  if (had && !gone && !(had.sound.state === 'failed' && Date.now() - had.at > AGAIN_MS)) {
    // one whose other voice is still to come gets the words with it
    if (heard && !had.heard && had.sound.state === 'ready' && !had.sound.making && !had.sound.voiceless) {
      had.heard = true;
      inQueue(async () => {
        const got = await (as ? inVoice(whose, id, (stop) => make(film, line, take, how, { as, ...line_ }, stop)) : make(film, line, take, how));
        if (!got) { had.heard = false; return; }
        if (got.sound.state === 'ready' && had.sound.state === 'ready' && got.sound.seconds !== had.sound.seconds && now.made.get(id) === had) now.made.set(id, { ...got, at: Date.now(), heard });
      }, as ? RANK.voice : RANK.sound);
    }
    return had.sound;
  }
  now.made.set(id, { sound: { state: 'preparing' }, at: Date.now() });
  inQueue(async () => {
    if (now.wanted.get(whose) !== id) { now.made.delete(id); return; }       // recorded or chosen anew meanwhile
    const own = await make(film, line, take, how);
    const { sound } = own;
    if (!as || sound.state !== 'ready') { now.made.set(id, { ...own, at: Date.now(), heard }); return; }
    now.made.set(id, { ...own, sound: { ...sound, making: true }, at: Date.now(), heard });
    const say = async (): Promise<void> => {
      if (now.wanted.get(whose) !== id) { now.made.delete(id); return; }
      const words = heard || await exists(path.join(film.dir, take.replace(/\.\w+$/, '.stt.json')));      // it was listened to meanwhile
      const other = await inVoice(whose, id, (stop) => make(film, line, take, how, { as, ...line_ }, stop));
      if (!other) { inQueue(say, RANK.voice); return; }                     // stopped, which is no failure: chosen again meanwhile, or let go
      if (now.wanted.get(whose) !== id) { now.made.delete(id); return; }
      now.made.set(id, { ...(other.sound.state === 'ready' ? other : { ...own, sound: { ...sound, voiceless: true as const } }), at: Date.now(), heard: words });
    };
    inQueue(say, RANK.voice);
  }, newest ? RANK.newest : RANK.sound);
  return { state: 'preparing' };
}

/** What says a line in another voice, so that it can be stopped when nobody wants that any more: undefined then. */
async function inVoice<T>(whose: string, id: string, run: (stop: AbortSignal) => Promise<T>): Promise<T | undefined> {
  const stop = new AbortController();
  now.saying.set(whose, { id, stop });
  try { const got = await run(stop.signal); return stop.signal.aborted ? undefined : got; } finally { now.saying.delete(whose); }
}

/** A press asks for a sound once more that could not be made: one recording's, or all of a film's. */
export function tryAgain(film: FilmTarget, take?: string): void {
  const of = take ? `${path.join(film.dir, take)} ` : film.dir + path.sep;
  for (const [id, { sound }] of now.made) if (id.startsWith(of) && (sound.state === 'failed' || (sound.state === 'ready' && sound.voiceless && sound.came === undefined))) now.made.delete(id);
}

/** Lines were built, which can have found other goes: one that had other words to hear is asked for anew, as the film has it now. */
function asInFilm(film: FilmTarget, lines: string[]): void {
  for (const l of lines) { const id = now.wanted.get(`${film.dir} ${l}`); const s = id && now.made.get(id)?.sound; if (s && s.state === 'ready' && s.came !== undefined) now.made.delete(id); }
}

async function make(film: FilmTarget, line: string, take: string, how: How, voice?: Said & { as: string }, stop?: AbortSignal): Promise<Omit<Made, 'at'>> {
  const got = await voiceTool(film, 'polish.py', ['preview', path.join(film.dir, take), '--film', film.dir, '--line', line, '--how', how, ...(voice ? ['--voice', voice.as, `--words=${voice.words}`, '--language', voice.language ?? 'en'] : ['--voice', 'own'])], voice ? VOICE_MS : MAKE_MS, stop);
  let why = 'why' in got ? got.why : 'its answer does not read';
  if ('out' in got) {
    try {
      const p = asRecord(JSON.parse(got.out));
      const key = path.basename(path.dirname(asString(p?.after_file) ?? ''));
      const [seconds, words, rating, came] = [asNumber(p?.seconds), asString(p?.words), p?.rating, asString(p?.other_words)];
      if (previewFile(key, 'after.wav') && await exists(previewFile(key, 'after.wav')!) && seconds && words && (rating === 'good' || rating === 'fine' || rating === 'again')) {
        const url = (name: string) => `/api/record/${encodeURIComponent(film.slug)}/preview/${key}/${name}`;
        return { key, sound: { state: 'ready', before: url('before.wav'), after: url('after.wav'), seconds, rating, words, did: (Array.isArray(p?.did) ? p.did : []).filter((x) => typeof x === 'string'), ...(came !== undefined ? { voiceless: true as const, came } : p?.unheard === true ? { unheard: true as const } : {}) } };
      }
      why = 'its files are not in the app’s own folder';
    } catch { /* it does not read */ }
  }
  if (!stop?.aborted) console.warn(`[record page] ${film.slug}, ${take}${voice ? ` as ${voice.as}` : ''}: no before and after: ${why}`);
  return { sound: { state: 'failed' } };
}

// ---- a line that is in the film already

const LINE_MS = 60_000;
/** record.py --no-wait: another run (Alma's, say) is writing the film's lines. */
const TAKEN = 75;
/** A run that holds them this long hangs, or is a long one: the page then says that the film has the sound from before, with Try again. */
const waitMs = (): number => Number(process.env.HARNESS_RECORD_WAIT_MS) || 5 * 60_000;
export const isBuilding = (film: FilmTarget): boolean => now.building.has(film.slug) || now.choosing.has(film.slug);
/** Writes a choice down and has the lines built after it (buildAgain()), so that no page sees the one without the other. */
export async function thenBuild<T>(film: FilmTarget, write: () => Promise<void>, build: () => T): Promise<T> {
  now.choosing.add(film.slug);
  try { await write(); return build(); } finally { now.choosing.delete(film.slug); }
}

/** Builds lines again behind the answer, after what is being filed. `which`: looks at the film when a turn comes, and names those that
 *  still have another edit or voice than they are to have, and those of `once` that are to have another go; none when spec.py is not the
 *  list's any more. Those in the owner's own voice go together, in seconds; one in another voice is a job of its own, so that a new
 *  recording, a check and Send wait for one line at most. `changed`: lines that are to sound otherwise since this press.
 *  From now on they are being built; the call it gives begins, so that what the page's answer asks for (the sounds to hear) goes first. */
export function buildAgain(film: FilmTarget, which: (once: ReadonlySet<string>) => Promise<{ lines: { id: string; voiced: boolean }[]; filing: boolean }>, { once, changed }: { once?: string; changed: (line: string) => boolean }): () => void {
  const there = now.building.get(film.slug);
  if (there) {                                                              // it looks once more when it is done
    there.more = true;
    if (once) there.once.add(once);
    if (there.now && changed(there.now.line)) there.now.stop.abort();
    return () => undefined;
  }
  const mine: Building = { more: false, once: new Set(once ? [once] : []) };
  now.building.set(film.slug, mine);
  /** Those it had a go at: one that can't be built is not tried without end. */
  const tried = new Set<string>();
  let since: number | undefined;
  const turn = async (voices: boolean): Promise<void> => {
    const rank = voices ? RANK.voice : RANK.rest;
    const later = () => { setTimeout(() => inQueue(() => turn(voices), rank), 1000); };
    if (mine.more) { mine.more = false; tried.clear(); }
    let left = 0;
    try {
      const { lines: all, filing } = await which(mine.once);
      if (filing) { later(); return; }
      const open = all.filter((l) => !tried.has(l.id));
      const plain = open.filter((l) => !l.voiced);
      if (open.length && !plain.length && !voices) { inQueue(() => turn(true), RANK.voice); return; }
      const lines = (plain.length ? plain : open.slice(0, 1)).map((l) => l.id);
      left = open.length - lines.length;
      if (lines.length) {
        const stop = new AbortController();
        if (!plain.length) mine.now = { line: lines[0], stop };
        const args = ['--film', film.dir, '--no-wait', ...(left ? ['--no-read'] : []), '--redo', ...lines];
        const got = await voiceTool(film, 'record.py', args, LINE_MS + lines.length * LINE_MS + (plain.length ? 0 : VOICE_MS), stop.signal);
        mine.now = undefined;
        // it waits for them outside the queue, where it holds up nobody
        if ('why' in got && got.code === TAKEN && Date.now() - (since ??= Date.now()) < waitMs()) { later(); return; }
        since = undefined;
        for (const l of lines) { tried.add(l); mine.once.delete(l); }
        asInFilm(film, lines);
        await new Writer('record page', film.show).ran(`tools/voices/record.py --redo ${lines.join(' ')}`, film.show(path.join(film.dir, 'audio')));
        if ('why' in got && !stop.signal.aborted) console.error(`[record page] ${film.slug}: ${lines.join(', ')} not built again: ${got.why}`);
        pokeFilm(film.slug);
      }
    } catch (e) {
      console.error(`[record page] ${film.slug}: lines not built again:`, e);
      left = 0;
    }
    if (mine.more) inQueue(() => turn(false));
    else if (left) inQueue(() => turn(true), RANK.voice);
    else now.building.delete(film.slug);
  };
  return () => inQueue(() => turn(false));
}
