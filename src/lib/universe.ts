// A universe: a page or a show with its own characters and their voices, films, usual style, brand and private moments (<library>/universes/<id>/universe.json, which
// studio/tools/blender/universe.py alone writes). It lists its characters, and a character may be in two. A film is in one by the project its brief
// names: the universe's name, or one it had before. Client-safe: no node imports.
import type { How } from './how';
import { sameKey } from './project';

/** Every part may be missing, and one whose file is gone is. */
export interface Brand {
  web?: string;
  colours?: { name: string; hex: string }[];
  /** For the media route; `v` changes with the file. */
  logo?: { path: string; v: number };
  /** One of its moments, by the name on its card. */
  outro?: { id: string; name: string };
  note?: string;
}
/** Whose voice the lines are in that the owner records for a character: theirs, or one of the voice box's. `how`: its edit; none chosen without. */
export interface UniverseVoice { voice: 'own' | (string & {}); how?: How }
/** Whom the voices have beside the characters. */
export const NARRATOR = 'narrator';
export interface Universe {
  id: string;
  name: string;
  /** The names it had before. */
  was: string[];
  /** Its usual style; none yet without. */
  style?: string;
  /** Library models, by their ids: those that are there. */
  characters: string[];
  /** By the character's id, or `narrator`: what a new film starts with. */
  voices: Record<string, UniverseVoice>;
  /** The owner's own moments that are only for this one. */
  moments: string[];
  brand: Brand;
}
export interface BrokenUniverse { id: string; why: string }

export const UNIVERSE_NAME_MAX = 60;

/** Which universe a project is: the one with that name, else the one that had it before, else none. */
export function universeOf(project: string | undefined | null, universes: readonly Universe[]): Universe | undefined {
  if (!project) return undefined;
  const same = (n: string) => sameKey(n) === sameKey(project);
  return universes.find((u) => same(u.name)) ?? universes.find((u) => u.was.some(same));
}

/** The universes a character is in. */
export const universesWith = (model: string, universes: readonly Universe[]): Universe[] => universes.filter((u) => u.characters.includes(model));

/** "Sunny Bakery and Moon Radio", "A, B and C". */
export const andWords = (names: readonly string[]): string => (names.length < 2 ? names.join('') : `${names.slice(0, -1).join(', ')} and ${names.at(-1)}`);
