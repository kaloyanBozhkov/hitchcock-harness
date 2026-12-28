// The record page's list (<film>/voices/record/sheet.json, written by studio/tools/voices/record_page.py make), read and
// checked for the page, with the pictures the film has now. The app never reads voices/spec.py or numbers a line itself:
// spec.py is the film's own Python, and only its bytes are looked at here, to say that the list is older than it.
// The list names no file. Its ids are checked, and every picture is found by them among the film's own files, so a list
// with a path in it opens nothing.
import { createHash } from 'node:crypto';
import path from 'node:path';
import { personOf } from '@/lib/person';
import { isSceneId, sceneLabel } from '@/lib/scene-id';
import { filmTarget, type FilmTarget } from '../actions/film';
import { readCharacters } from '../films/read/cast';
import { readLocations } from '../films/read/locations';
import { sceneNamesOfFilm } from '../films/read/sceneNames';
import { abs, asRecord, asString, readJson, readText, Warnings, type FilmCtx } from '../films/util';

/** `read`: the words as they stand on the page, a written "(beat)" and "[directions]" where the feeling changes in them;
 *  `words`: only what is said, nothing for a line that is only a sound ("[laughs]"). */
export interface RecordLine { id: string; character: string; feeling: string; words: string; read: string }
export interface RecordCharacter { id: string; name: string; language?: string; /** The owner speaks them. */ own?: true; /** From the front, or their face; as the media route takes it. */ picture?: string }
export interface RecordScene { id: string; /** "S2.1", as every page of the film names it. */ label: string; title: string; happens: string; /** Who is in it: characters' ids. */ people: string[]; /** The place's picked background. */ picture?: string; lines: RecordLine[] }
export interface RecordSheet { characters: RecordCharacter[]; scenes: RecordScene[]; /** script.md or voices/spec.py is not the one the list was made from. */ changed?: true }
/** `sheet`: null while there is no list yet. */
export interface RecordView { film: { slug: string; title: string }; sheet: RecordSheet | null }

/** Why the page has nothing to show, in words for the owner. */
export class RecordRefused extends Error {
  constructor(message: string, readonly status: 404 | 409 | 422) { super(message); }
}

const SHEET = 'voices/record/sheet.json';
const VERSION = 1;
const LINE_ID = /^V\d+[A-Za-z]?$/;
const CHARACTER_ID = /^C\d+[a-z]?$/;
const PLACE_ID = /^L\d+$/;
/** A pick-up's id, in any alphabet, as the studio reads it (tools/lib/scene_id.py FIX_NAME). */
const PICK_UP = /^FIX-[\p{L}\p{N}_-]+(?:\.\p{Nd}+[\p{L}\p{N}_-]*)*$/u;
const SOURCES = ['script.md', 'voices/spec.py'];

interface Listed extends RecordSheet { places: Map<string, string>; sums: Record<string, unknown> }

/** The list as the studio's tool wrote it; undefined when any of it is not what the tool writes. */
export function parseSheet(raw: unknown): Listed | undefined {
  const top = asRecord(raw);
  if (!top || top.version !== VERSION || !Array.isArray(top.characters) || !Array.isArray(top.scenes) || !Array.isArray(top.own)) return undefined;
  const own = new Set(top.own);
  const characters = top.characters.map((x): RecordCharacter | undefined => {
    const c = asRecord(x);
    const [id, name, language] = [asString(c?.id), asString(c?.name), asString(c?.language)];
    return id && name && CHARACTER_ID.test(id) ? { id, name, ...(language ? { language } : {}), ...(own.has(id) ? { own: true as const } : {}) } : undefined;
  });
  const known = new Set(characters.map((c) => c?.id));
  const places = new Map<string, string>();
  const lineIds = new Set<string>();
  const lineOf = (x: unknown): RecordLine | undefined => {
    const l = asRecord(x);
    const [id, character, feeling, words, read] = [l?.id, l?.character, l?.feeling, l?.words, l?.read].map(asString);
    if (!id || !LINE_ID.test(id) || lineIds.has(id) || !character || !known.has(character) || feeling === undefined || words === undefined || !read) return undefined;
    lineIds.add(id);
    return { id, character, feeling, words, read };
  };
  const scenes = top.scenes.map((x): RecordScene | undefined => {
    const s = asRecord(x);
    const [id, title, happens, place] = [s?.id, s?.title, s?.happens, s?.place].map(asString);
    if (!id || !(isSceneId(id) || PICK_UP.test(id)) || title === undefined || happens === undefined || !Array.isArray(s?.people) || !Array.isArray(s?.lines)) return undefined;
    if (place && !PLACE_ID.test(place)) return undefined;
    const lines = s.lines.map(lineOf);
    if (!lines.every((l) => l !== undefined) || !s.people.every((p): p is string => known.has(p as string))) return undefined;
    if (place) places.set(id, place);
    return { id, label: id, title, happens, people: s.people, lines };
  });
  if (!characters.every((c) => c !== undefined) || !scenes.every((s) => s !== undefined) || !scenes.length) return undefined;
  return { characters, scenes, places, sums: asRecord(top.sums) ?? {} };
}

/** Whether the script or the lines' table is another one than the list was made from. */
async function olderThan(ctx: FilmCtx, sums: Record<string, unknown>): Promise<boolean> {
  const now = await Promise.all(SOURCES.map((rel) => readText(abs(ctx, rel)).then((text) => (text === undefined ? undefined : `sha256:${createHash('sha256').update(text).digest('hex')}`))));
  return now.some((sum, i) => sum !== sums[SOURCES[i]]);
}

/** The list with what the film has now: its pictures, its scenes' shown names, and who speaks with own recordings. */
async function dressed(film: FilmTarget, { characters, scenes, places, sums }: Listed): Promise<RecordSheet> {
  const ctx: FilmCtx = { dir: film.dir, warn: new Warnings() };
  const none = new Map<string, string>();
  const [cast, locations, voices, names, changed] = await Promise.all([
    readCharacters(ctx, undefined, [], false, true),
    readLocations(ctx, none, none, new Map(), none, [], true),
    readJson<Record<string, unknown>>(ctx, 'voices/cast.json'),
    sceneNamesOfFilm(film.slug, film.dir),
    olderThan(ctx, sums),
  ]);
  const media = (rel?: string) => (rel ? { picture: film.show(path.join(film.dir, rel)) } : {});
  const faceOf = (id: string) => { const c = cast.find((x) => x.id === id) ?? cast.find((x) => x.id === personOf(id)); return c?.model?.picture ?? c?.picks?.face ?? c?.sheet?.path; };
  const placeOf = (scene: string) => { const l = locations.find((x) => x.id === places.get(scene)); return l?.master?.picked ? l.master.path : undefined; };
  // every look of a person (C01b) has their voice
  const own = new Set(Object.entries(asRecord(voices) ?? {}).filter(([, row]) => asRecord(row)?.voice_type === 'own').map(([id]) => personOf(id)));
  return {
    characters: characters.map((c) => ({ ...c, ...(own.has(personOf(c.id)) ? { own: true as const } : {}), ...media(faceOf(c.id)) })),
    scenes: scenes.map((s) => ({ ...s, label: sceneLabel(names, s.id), ...media(placeOf(s.id)) })),
    ...(changed ? { changed: true as const } : {}),
  };
}

export async function recordView(slug: string): Promise<RecordView> {
  const film = await filmTarget(slug);
  if (!film) throw new RecordRefused('There is no film at this link. Ask for the link again.', 404);
  const routes = film.video ? [film.video, ...Object.values(film.video.scenes)] : [];
  if (!routes.some((r) => r.backend === 'blender')) throw new RecordRefused(`${film.title} is not made in Blender. Only a Blender film can have your own voice.`, 409);
  const at = { slug, title: film.title };
  const text = await readText(path.join(film.dir, SHEET));
  if (text === undefined) return { film: at, sheet: null };
  let raw: unknown;
  try { raw = JSON.parse(text); } catch { raw = undefined; }
  const listed = parseSheet(raw);
  if (!listed) throw new RecordRefused(`The list of lines of ${film.title} can’t be read. Ask for it to be made again: the link stays the same.`, 422);
  return { film: at, sheet: await dressed(film, listed) };
}
