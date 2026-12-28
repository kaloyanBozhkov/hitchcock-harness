// How the owner's recordings sound in the film (#225): as recorded, clean or studio, the three edits of the studio's
// tools/voices/polish.py; and how high, so that one voice can speak several creatures (#223). The choice is <film>/voices/polish.json,
// {"C01": {"how": "studio", "pitch": 8}, "V05": "raw"}, a word alone where there is no pitch: for each of the two a line's own first,
// then its character's, then clean and as it is. record.py goes by it when a line is built, so it holds for what is sent later too.
//   hearLine()   a recording before and after that edit, equally loud, made by polish.py preview: the function that makes the film's
//                line, so what is heard is what the film gets. It keeps the two files in the app's harness folder. What was
//                made is remembered here only; an app that started again asks once more, and gets them from there.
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
import { RecordRefused } from './sheet';

export const HOWS = ['raw', 'clean', 'studio'] as const;
export type How = (typeof HOWS)[number];
export const isHow = (x: unknown): x is How => HOWS.includes(x as How);
/** `pitch`: half-tones higher, or lower. */
export interface Edit { how: How; pitch: number }
const DEFAULT: Edit = { how: 'clean', pitch: 0 };
/** As polish.py takes it. */
const MOST_PITCH = 12;
export const isPitch = (x: unknown): x is number => typeof x === 'number' && Math.abs(x) <= MOST_PITCH;

/** `rating` and `words`: is the recording good enough, in a sentence for who made it. */
export type LineSound = { state: 'preparing' | 'failed' } | { state: 'ready'; before: string; after: string; seconds: number; rating: 'good' | 'fine' | 'again'; words: string; /** What the edit did, in words. */ did: string[] };

const MAKE_MS = 120_000;
/** A sound that could not be made is tried again after this long, at the next look. */
const AGAIN_MS = 5 * 60_000;
/** `heard`: with the words Whisper heard, by which a tap on Stop is told from a last short word. */
type Made = { sound: LineSound; key?: string; at: number; heard?: boolean };
/** On globalThis: every route bundle that loads this module has to see the same. `wanted`: the last one asked for of each line. */
const G = globalThis as unknown as { __hhRecordHear?: { made: Map<string, Made>; wanted: Map<string, string>; building: Map<string, { more: boolean }> } };
const now = (G.__hhRecordHear ??= { made: new Map(), wanted: new Map(), building: new Map() });

// ---- the choice

export type Picks = Record<string, Partial<Edit>>;
export interface Choices { picks: Picks; text?: string; /** The file does not read. It holds somebody's choices, so nothing is written over it. */ broken?: true }
const file = (film: FilmTarget): string => path.join(film.dir, 'voices', 'polish.json');

/** voices/polish.json as polish.py reads it. */
export async function readChoices(film: FilmTarget): Promise<Choices> {
  const text = await readText(file(film));
  if (text === undefined) return { picks: {} };
  try {
    const got = asRecord(JSON.parse(text));
    const picks = Object.entries(got ?? {}).map(([k, v]): [string, Record<string, unknown>] => {
      const e = asRecord(v) ?? { how: v };
      return [k, typeof e.how === 'string' ? { ...e, how: e.how.toLowerCase() } : e];
    });
    const reads = ([, e]: [string, Record<string, unknown>]) => Object.entries(e).every(([k, v]) => (k === 'how' ? isHow(v) : k === 'pitch' && isPitch(v)));
    if (got && picks.every(reads)) return { picks: Object.fromEntries(picks) as Picks, text };
  } catch { /* said by the page */ }
  return { picks: {}, text, broken: true };
}

/** What somebody chose for a line; undefined when nobody did. */
const chosen = ({ picks }: Choices, line: string, character: string): Edit | undefined => (picks[line] || picks[character] ? { ...DEFAULT, ...picks[character], ...picks[line] } : undefined);
export const editOf = (c: Choices, line: string, character: string): Edit => chosen(c, line, character) ?? DEFAULT;

/** Whether a line is in the film with another edit than it is to have (record.py wanted()). `edit`: the one it was built with;
 *  none for a line from before there was a choice, which stays as it is until somebody chooses. */
export const differs = (c: Choices, line: string, character: string, edit: Edit | undefined): boolean => {
  const to = chosen(c, line, character) ?? (edit && DEFAULT);
  return to?.how !== edit?.how || to?.pitch !== edit?.pitch;
};

export async function saveChoices(film: FilmTarget, { text, broken }: Choices, picks: Picks, note: string): Promise<void> {
  if (broken) throw new RecordRefused('How your lines sound can’t be changed: the file with the choices is broken. Tell Alma, or whoever gave you the link.', 409);
  const w = new Writer('record page', film.show);
  const next = `${JSON.stringify(Object.fromEntries(Object.entries(picks).filter(([, e]) => Object.keys(e).length).map(([k, e]) => [k, e.how && e.pitch === undefined ? e.how : e] as const).sort(([a], [b]) => a.localeCompare(b, 'en'))), null, 1)}\n`;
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
 *  that is made again behind the page, which goes on with the one it has unless the length is another now. */
export async function hearLine(film: FilmTarget, line: string, take: string, edit: Edit, heard: boolean, newest = false): Promise<LineSound> {
  const id = `${path.join(film.dir, take)} ${edit.how} ${edit.pitch}`;
  const whose = `${film.dir} ${line}`;
  now.wanted.set(whose, id);
  const had = now.made.get(id);
  const gone = had?.key !== undefined && !(await exists(path.join(previews(), had.key, 'after.wav')));
  if (had && !gone && !(had.sound.state === 'failed' && Date.now() - had.at > AGAIN_MS)) {
    if (heard && !had.heard && had.sound.state === 'ready') {
      had.heard = true;
      inQueue(async () => {
        const got = await make(film, line, take, edit);
        if (got.sound.state === 'ready' && had.sound.state === 'ready' && got.sound.seconds !== had.sound.seconds && now.made.get(id) === had) now.made.set(id, { ...got, at: Date.now(), heard });
      }, RANK.sound);
    }
    return had.sound;
  }
  now.made.set(id, { sound: { state: 'preparing' }, at: Date.now() });
  inQueue(async () => {
    if (now.wanted.get(whose) !== id) { now.made.delete(id); return; }       // recorded or chosen anew meanwhile
    now.made.set(id, { ...(await make(film, line, take, edit)), at: Date.now(), heard });
  }, newest ? RANK.newest : RANK.sound);
  return { state: 'preparing' };
}

async function make(film: FilmTarget, line: string, take: string, { how, pitch }: Edit): Promise<Omit<Made, 'at'>> {
  const got = await voiceTool(film, 'polish.py', ['preview', path.join(film.dir, take), '--film', film.dir, '--line', line, '--how', how, '--pitch', String(pitch)], MAKE_MS);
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
  console.warn(`[record page] ${film.slug}, ${take}: no before and after: ${why}`);
  return { sound: { state: 'failed' } };
}

// ---- a line that is in the film already

const LINE_MS = 60_000;
/** record.py --no-wait: another run (Alma's, say) is writing the film's lines. */
const TAKEN = 75;
export const isBuilding = (film: FilmTarget): boolean => now.building.has(film.slug);

/** Builds lines again behind the answer, after what is being filed. `which`: looks at the film when its turn comes, and names
 *  those that still have another edit than they are to have; none when spec.py is not the list's any more. */
export function buildAgain(film: FilmTarget, which: () => Promise<{ lines: string[]; filing: boolean }>): void {
  const mine = { more: false };
  const there = now.building.get(film.slug);
  if (there) { there.more = true; return; }                                // it looks once more when it is done
  now.building.set(film.slug, mine);
  const turn = async (): Promise<void> => {
    mine.more = false;
    try {
      const { lines, filing } = await which();
      if (filing) { setTimeout(() => inQueue(turn), 1000); return; }
      if (lines.length) {
        const got = await voiceTool(film, 'record.py', ['--film', film.dir, '--no-wait', '--redo', ...lines], LINE_MS + lines.length * LINE_MS);
        // it waits for them outside the queue, where it holds up nobody
        if ('why' in got && got.code === TAKEN) { setTimeout(() => inQueue(turn), 1000); return; }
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
