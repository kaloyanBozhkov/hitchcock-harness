// The record page's list (<film>/voices/record/sheet.json, written by studio/tools/voices/record_page.py make), read and
// checked for the page, with the pictures the film has now. The app never reads voices/spec.py or numbers a line itself:
// spec.py is the film's own Python, and only its bytes are looked at here, to say that the list is older than it.
// The list names no file. Its ids are checked, and every picture is found by them among the film's own files, so a list
// with a path in it opens nothing. What the owner recorded and sent is state.ts's.
import { createHash } from 'node:crypto';
import path from 'node:path';
import { personOf } from '@/lib/person';
import { isSceneId, sceneLabel } from '@/lib/scene-id';
import { filmTarget, type FilmTarget } from '../actions/film';
import { readCharacters } from '../films/read/cast';
import { readLocations } from '../films/read/locations';
import { sceneNamesOfFilm } from '../films/read/sceneNames';
import { abs, asNumber, asRecord, asString, readJson, readText, Warnings, type FilmCtx } from '../films/util';

/** `read`: the words as they stand on the page, a written "(beat)" and "[directions]" where the feeling changes in them;
 *  `words`: only what is said, nothing for a line that is only a sound ("[laughs]"); `fold`: the same as the studio
 *  compares them. */
export interface ListLine { id: string; character: string; feeling: string; words: string; read: string; fold: string; /** Seconds from the last word of the line before to its first, as the script wants it; less than none: it cuts in. */ gap: number; /** Where the talk the film is made from has it, word for word. */ talk?: InTalk }
/** A line's place in the talk: `words`, its first and last there, as one word to know it by; `start` and `end` in seconds of that recording.
 *  `why`: it can't be cut out cleanly, and is to be recorded: it runs on into the next word there · there is sound in it or beside it that no word stands for · a
 *  long pause is in it (the studio's talk.py span()). */
export interface InTalk { recording: string; words: string; start: number; end: number; why?: 'runs on' | 'unwritten' | 'pause' }
export interface ListCharacter { id: string; name: string; language?: string; /** The list has them as the owner's. */ own?: true; /** Who they are in the film's universe: a model of the library, or its narrator. */ member?: string }
export interface ListScene { id: string; title: string; happens: string; /** Who is in it: characters' ids. */ people: string[]; /** The place's id. */ place?: string; lines: ListLine[] }
export type GoesOn = 'alma' | 'director';
export interface List { /** The talk the film is made from. */ talk?: string; characters: ListCharacter[]; scenes: ListScene[]; goesOn: GoesOn; /** Of script.md and voices/spec.py, as the list was made from them. */ sums: Record<string, string> }

/** Why the page has nothing to show, or a press did nothing, in words for the owner. `stale`: the page is older than the
 *  film's state, and has to look again. `sound`: it is the recording itself that will not do, so sending it again is no use. */
export class RecordRefused extends Error {
  constructor(message: string, readonly status: 400 | 404 | 409 | 422, readonly stale = false, readonly sound = false) { super(message); }
}

const SHEET = 'voices/record/sheet.json';
const VERSION = 1;
/** Between two lines when the list does not say (a list from before it did): the studio's own default. */
const GAP = 0.5;
const LINE_ID = /^V\d+[A-Za-z]?$/;
const CHARACTER_ID = /^C\d+[a-z]?$/;
/** A talk's folder, and a recording in it (src/lib/talk.ts). */
const TALK = /^[a-z0-9][a-z0-9-]{0,80}$/;
const TALK_TAKE = /^P\d{2,3}-\d+$/;
const PLACE_ID = /^L\d+$/;
/** A pick-up's id, in any alphabet, as the studio reads it (tools/lib/scene_id.py FIX_NAME). */
const PICK_UP = /^FIX-[\p{L}\p{N}_-]+(?:\.\p{Nd}+[\p{L}\p{N}_-]*)*$/u;
const SOURCES = ['script.md', 'voices/spec.py'];

/** A line's place in the talk; undefined for what the tool does not write. */
function placeOf(raw: unknown): InTalk | undefined {
  const t = asRecord(raw);
  const [recording, first, last, start, end] = [asString(t?.recording), asNumber(t?.first), asNumber(t?.last), asNumber(t?.start), asNumber(t?.end)];
  if (!recording || !TALK_TAKE.test(recording) || first === undefined || last === undefined || start === undefined || end === undefined) return undefined;
  const why = t?.why;
  return { recording, words: `${first}-${last}`, start, end, ...(why === 'runs on' || why === 'unwritten' || why === 'pause' ? { why } : {}) };
}

/** The list as the studio's tool wrote it; undefined when any of it is not what the tool writes. */
export function parseSheet(raw: unknown): List | undefined {
  const top = asRecord(raw);
  if (!top || top.version !== VERSION || !Array.isArray(top.characters) || !Array.isArray(top.scenes) || !Array.isArray(top.own)) return undefined;
  const own = new Set(top.own);
  const talk = asString(top.talk) && TALK.test(top.talk as string) ? (top.talk as string) : undefined;
  const characters = top.characters.map((x): ListCharacter | undefined => {
    const c = asRecord(x);
    const [id, name, language, member] = [asString(c?.id), asString(c?.name), asString(c?.language), asString(c?.member)];
    return id && name && CHARACTER_ID.test(id) ? { id, name, ...(language ? { language } : {}), ...(own.has(id) ? { own: true as const } : {}), ...(member ? { member } : {}) } : undefined;
  });
  const known = new Set(characters.map((c) => c?.id));
  const lineIds = new Set<string>();
  const lineOf = (x: unknown): ListLine | undefined => {
    const l = asRecord(x);
    const [id, character, feeling, words, read, fold] = [l?.id, l?.character, l?.feeling, l?.words, l?.read, l?.fold].map(asString);
    if (!id || !LINE_ID.test(id) || lineIds.has(id) || !character || !known.has(character) || feeling === undefined || words === undefined || !read || fold === undefined) return undefined;
    lineIds.add(id);
    const at = talk && placeOf(l?.talk);
    return { id, character, feeling, words, read, fold, gap: asNumber(l?.gap) ?? GAP, ...(at ? { talk: at } : {}) };
  };
  const scenes = top.scenes.map((x): ListScene | undefined => {
    const s = asRecord(x);
    const [id, title, happens, place] = [s?.id, s?.title, s?.happens, s?.place].map(asString);
    if (!id || !(isSceneId(id) || PICK_UP.test(id)) || title === undefined || happens === undefined || !Array.isArray(s?.people) || !Array.isArray(s?.lines)) return undefined;
    if (place && !PLACE_ID.test(place)) return undefined;
    const lines = s.lines.map(lineOf);
    if (!lines.every((l) => l !== undefined) || !s.people.every((p): p is string => known.has(p as string))) return undefined;
    return { id, title, happens, people: s.people, ...(place ? { place } : {}), lines };
  });
  if (!characters.every((c) => c !== undefined) || !scenes.every((s) => s !== undefined) || !scenes.length) return undefined;
  const sums = Object.fromEntries(Object.entries(asRecord(top.sums) ?? {}).filter((x): x is [string, string] => typeof x[1] === 'string'));
  return { ...(talk ? { talk } : {}), characters, scenes, goesOn: top.goes_on === 'director' ? 'director' : 'alma', sums };
}

const ctxOf = (film: FilmTarget): FilmCtx => ({ dir: film.dir, warn: new Warnings() });

/** Whether script.md or voices/spec.py is another one than the list was made from, byte for byte (a file that is not good
 *  UTF-8 never has the sum of its own bytes here, so it counts as another). */
export async function isOld(film: FilmTarget, { sums }: List): Promise<boolean> {
  const now = await Promise.all(SOURCES.map((rel) => readText(abs(ctxOf(film), rel)).then((text) => (text === undefined ? undefined : `sha256:${createHash('sha256').update(text).digest('hex')}`))));
  return now.some((sum, i) => sum !== sums[SOURCES[i]]);
}

/** What the film has now for the list's characters and scenes: pictures as the media route takes them, a scene's shown name,
 *  and who is marked as speaking with own recordings. */
export async function filmNow(film: FilmTarget, { scenes }: List) {
  const ctx = ctxOf(film);
  const none = new Map<string, string>();
  const [cast, locations, voices, names] = await Promise.all([
    readCharacters(ctx, undefined, [], false, true),
    readLocations(ctx, none, none, new Map(), none, [], true),
    readJson<Record<string, unknown>>(ctx, 'voices/cast.json'),
    sceneNamesOfFilm(film.slug, film.dir),
  ]);
  const media = (rel?: string) => (rel ? film.show(path.join(film.dir, rel)) : undefined);
  // every look of a person (C01b) has their voice
  const own = new Set(Object.entries(asRecord(voices) ?? {}).filter(([, row]) => asRecord(row)?.voice_type === 'own').map(([id]) => personOf(id)));
  const place = new Map(scenes.map((s) => [s.id, locations.find((l) => l.id === s.place)?.master]));
  return {
    face: (id: string) => { const c = cast.find((x) => x.id === id) ?? cast.find((x) => x.id === personOf(id)); return media(c?.model?.picture ?? c?.picks?.face ?? c?.sheet?.path); },
    background: (scene: string) => { const m = place.get(scene); return m?.picked ? media(m.path) : undefined; },
    label: (scene: string) => sceneLabel(names, scene),
    own: (id: string) => own.has(personOf(id)),
  };
}

/** The film a record page is for, and its list; no list while there is none yet. */
export async function openList(slug: string): Promise<{ film: FilmTarget; list?: List }> {
  const film = await filmTarget(slug);
  if (!film) throw new RecordRefused('There is no film at this link. Ask for the link again.', 404);
  const routes = film.video ? [film.video, ...Object.values(film.video.scenes)] : [];
  if (!routes.some((r) => r.backend === 'blender')) throw new RecordRefused(`${film.title} is not made in Blender. Only a Blender film can have your own voice.`, 409);
  const text = await readText(path.join(film.dir, SHEET));
  if (text === undefined) return { film };
  let raw: unknown;
  try { raw = JSON.parse(text); } catch { raw = undefined; }
  const list = parseSheet(raw);
  if (!list) throw new RecordRefused(`The list of lines of ${film.title} can’t be read. Ask for it to be made again: the link stays the same.`, 422);
  return { film, list };
}
