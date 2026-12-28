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
import { aboutSeconds } from './voices';

export const HOWS = ['raw', 'clean', 'studio'] as const;
export type How = (typeof HOWS)[number];
export const isHow = (x: unknown): x is How => HOWS.includes(x as How);
const DEFAULT: How = 'clean';

/** `rating` and `words`: is the recording good enough, in a sentence for who made it. */
export type LineSound = { state: 'preparing' | 'failed' } | { state: 'ready'; before: string; after: string; seconds: number; rating: 'good' | 'fine' | 'again'; words: string; /** What the edit did, in words. */ did: string[];
  /** `after` has the owner's own voice as yet: the one chosen is being made, in about so many seconds (unless nobody measured it) … */ making?: { about?: number }; /** … or it could not be made. */ voiceless?: true };

const MAKE_MS = 120_000;
/** The voice box waits its turn, loads a gigabyte and says the line; the tool gives a line 15 minutes, and most take one or less. */
const VOICE_MS = 20 * 60_000;
/** A sound that could not be made is tried again after this long, at the next look. */
const AGAIN_MS = 5 * 60_000;
/** `heard`: with the words Whisper heard, by which a tap on Stop is told from a last short word. */
type Made = { sound: LineSound; key?: string; at: number; heard?: boolean };
/** `wanted`: the last one asked for of each line. */
const now = shared('__hhRecordHear', 2, { made: new Map<string, Made>(), wanted: new Map<string, string>(), building: new Map<string, { more: boolean }>() });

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
    if (got && known && hows.every(([, v]) => isHow(v)) && voices.every(([, v]) => typeof v === 'string')) return { hows: Object.fromEntries(hows) as Record<string, How>, voices: Object.fromEntries(voices.filter(([, v]) => v)) as Record<string, string>, text };
  } catch { /* said by the page */ }
  return { hows: {}, text, broken: true };
}

export const chosen = ({ hows }: Choices, line: string, character: string): How | undefined => hows[line] ?? hows[character];
export const howOf = (c: Choices, line: string, character: string): How => chosen(c, line, character) ?? DEFAULT;

/** How a line in the film was built. `as`: the voice it was to be in; `came`: the words that came out in it, which were others, so that it
 *  has the owner's own voice. */
export interface Edit { how: How; as?: string; came?: string }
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

/** A line's recording before and after its edit: there, or being made from now on. `heard`: it was listened to. One made before
 *  that is made again behind the page, which goes on with the one it has unless the length is another now. `as`: the voice box's voice. */
export async function hearLine(film: FilmTarget, line: string, take: string, { how, as }: Pick<Edit, 'how' | 'as'>, heard: boolean, newest = false): Promise<LineSound> {
  const id = `${path.join(film.dir, take)} ${how}${as ? ` ${as}` : ''}`;
  const whose = `${film.dir} ${line}`;
  now.wanted.set(whose, id);
  const had = now.made.get(id);
  const gone = had?.key !== undefined && !(await exists(path.join(previews(), had.key, 'after.wav')));
  const failed = had && (had.sound.state === 'failed' || (had.sound.state === 'ready' && had.sound.voiceless));
  if (had && !gone && !(failed && Date.now() - had.at > AGAIN_MS)) {
    // one whose other voice is still to come gets the words with it
    if (heard && !had.heard && had.sound.state === 'ready' && !had.sound.making && !had.sound.voiceless) {
      had.heard = true;
      inQueue(async () => {
        const got = await make(film, line, take, how, as);
        if (got.sound.state === 'ready' && had.sound.state === 'ready' && got.sound.seconds !== had.sound.seconds && now.made.get(id) === had) now.made.set(id, { ...got, at: Date.now(), heard });
      }, RANK.sound);
    }
    return had.sound;
  }
  now.made.set(id, { sound: { state: 'preparing' }, at: Date.now() });
  inQueue(async () => {
    if (now.wanted.get(whose) !== id) { now.made.delete(id); return; }       // recorded or chosen anew meanwhile
    const own = await make(film, line, take, how);
    const { sound } = own;
    if (!as || sound.state !== 'ready') { now.made.set(id, { ...own, at: Date.now(), heard }); return; }
    const about = await aboutSeconds(sound.seconds);
    now.made.set(id, { ...own, sound: { ...sound, making: { ...(about !== undefined && { about }) } }, at: Date.now(), heard });
    inQueue(async () => {
      if (now.wanted.get(whose) !== id) { now.made.delete(id); return; }
      const other = await make(film, line, take, how, as);
      now.made.set(id, { ...(other.sound.state === 'ready' ? other : { ...own, sound: { ...sound, voiceless: true as const } }), at: Date.now(), heard: now.made.get(id)?.heard ?? heard });
    });
  }, newest ? RANK.newest : RANK.sound);
  return { state: 'preparing' };
}

/** A press asks for a sound once more that could not be made. */
export function tryAgain(film: FilmTarget): void {
  for (const [id, { sound }] of now.made) if (id.startsWith(film.dir + path.sep) && (sound.state === 'failed' || (sound.state === 'ready' && sound.voiceless))) now.made.delete(id);
}

async function make(film: FilmTarget, line: string, take: string, how: How, as?: string): Promise<Omit<Made, 'at'>> {
  const got = await voiceTool(film, 'polish.py', ['preview', path.join(film.dir, take), '--film', film.dir, '--line', line, '--how', how, '--voice', as ?? 'own'], as ? VOICE_MS : MAKE_MS);
  let why = 'why' in got ? got.why : 'its answer does not read';
  if ('out' in got) {
    try {
      const p = asRecord(JSON.parse(got.out));
      const key = path.basename(path.dirname(asString(p?.after_file) ?? ''));
      const [seconds, words, rating] = [asNumber(p?.seconds), asString(p?.words), p?.rating];
      if (previewFile(key, 'after.wav') && await exists(previewFile(key, 'after.wav')!) && seconds && words && (rating === 'good' || rating === 'fine' || rating === 'again')) {
        const url = (name: string) => `/api/record/${encodeURIComponent(film.slug)}/preview/${key}/${name}`;
        return { key, sound: { state: 'ready', before: url('before.wav'), after: url('after.wav'), seconds, rating, words, did: (Array.isArray(p?.did) ? p.did : []).filter((x) => typeof x === 'string') } };
      }
      why = 'its files are not in the app’s own folder';
    } catch { /* it does not read */ }
  }
  console.warn(`[record page] ${film.slug}, ${take}${as ? ` as ${as}` : ''}: no before and after: ${why}`);
  return { sound: { state: 'failed' } };
}

// ---- a line that is in the film already

const LINE_MS = 60_000;
/** record.py --no-wait: another run (Alma's, say) is writing the film's lines. */
const TAKEN = 75;
/** A run that holds them this long hangs, or is a long one: the page then says that the film has the sound from before, with Try again. */
const waitMs = (): number => Number(process.env.HARNESS_RECORD_WAIT_MS) || 5 * 60_000;
export const isBuilding = (film: FilmTarget): boolean => now.building.has(film.slug);

/** Builds lines again behind the answer, after what is being filed. `which`: looks at the film when its turn comes, and names
 *  those that still have another edit than they are to have; none when spec.py is not the list's any more. */
export function buildAgain(film: FilmTarget, which: () => Promise<{ lines: string[]; filing: boolean; /** Some of them in a voice of the voice box. */ voiced: boolean }>): void {
  const mine = { more: false };
  const there = now.building.get(film.slug);
  if (there) { there.more = true; return; }                                // it looks once more when it is done
  now.building.set(film.slug, mine);
  let since: number | undefined;
  const turn = async (): Promise<void> => {
    mine.more = false;
    try {
      const { lines, filing, voiced } = await which();
      if (filing) { setTimeout(() => inQueue(turn), 1000); return; }
      if (lines.length) {
        const got = await voiceTool(film, 'record.py', ['--film', film.dir, '--no-wait', '--redo', ...lines], LINE_MS + lines.length * (LINE_MS + (voiced ? VOICE_MS : 0)));
        // it waits for them outside the queue, where it holds up nobody
        if ('why' in got && got.code === TAKEN && Date.now() - (since ??= Date.now()) < waitMs()) { setTimeout(() => inQueue(turn), 1000); return; }
        since = undefined;
        await new Writer('record page', film.show).ran(`tools/voices/record.py --redo ${lines.join(' ')}`, film.show(path.join(film.dir, 'audio')));
        if ('why' in got) console.error(`[record page] ${film.slug}: ${lines.join(', ')} not built again: ${got.why}`);
        pokeFilm(film.slug);
      }
    } catch (e) {
      console.error(`[record page] ${film.slug}: lines not built again:`, e);
    }
    if (mine.more) inQueue(turn);
    else now.building.delete(film.slug);
  };
  inQueue(turn);
}
