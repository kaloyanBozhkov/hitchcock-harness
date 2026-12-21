// Scene ids and the names the user sees for them.
//
// A scene id is its folder's name: "S2", a lettered one "S2b", and a part "S2.1" (a scene split off S2
// is named after it with a part number, never the next free number). Ids stay the folder ids in data, files, routes,
// cut files and URLs. What the user sees can differ: a film whose split-off scenes already took the next free numbers
// (say S7 split off S2 and S6 off S3) keeps its folders and gives them shown names in one record,
// `<film>/harness/scene-names.json` ({ "S7": "S2.1", "S6": "S3.1" }), read with the film (server/films/read/
// sceneNames.ts) and carried in FilmState.sceneNames. Every display point goes through sceneLabel / sceneText here.
// Client-safe: no node imports.

/** The id body as a regex source: S, a number, and at most one part ("S2", "S2.1"). Letters are each pattern's own. */
export const SCENE_NUM = 'S\\d+(?:\\.\\d+)?';
/** A scene id: "S2", "S2b", "S2.1" (and "S2.1b"). */
export const SCENE_ID = /^S\d+(?:\.\d+)?[A-Za-z]?$/;
/** A scene id without a letter: "S2", "S2.1". */
export const SCENE_PLAIN = /^S\d+(?:\.\d+)?$/;

export const isSceneId = (s: string | undefined): s is string => !!s && SCENE_ID.test(s);

/** "S2.1b" → { n: 2, part: 1, letter: "b" }; undefined for anything else. */
export function parseSceneId(id: string): { n: number; part?: number; letter?: string } | undefined {
  const m = /^S(\d+)(?:\.(\d+))?([A-Za-z])?$/.exec(id);
  if (!m) return undefined;
  return { n: Number(m[1]), ...(m[2] !== undefined ? { part: Number(m[2]) } : {}), ...(m[3] ? { letter: m[3] } : {}) };
}

/** A scene id as its folder is named: "S", the numbers without leading zeros, a lower-case letter ("s03B" → "S3b");
 *  undefined for anything that is not a scene id. */
export function sceneIdKey(id: string): string | undefined {
  const p = /^s/i.test(id) ? parseSceneId(`S${id.slice(1)}`) : undefined;
  return p && `S${p.n}${p.part !== undefined ? `.${p.part}` : ''}${p.letter ? p.letter.toLowerCase() : ''}`;
}

/** The scene and the scenes it came from, nearest first, as their folders are named: "S2.1b" → S2.1b, S2.1, S2;
 *  "S2b" → S2b, S2; "S2" → S2; nothing for anything that is not a scene id. */
export function sceneLineage(id: string): string[] {
  const key = sceneIdKey(id);
  const p = key ? parseSceneId(key) : undefined;
  if (!key || !p) return [];
  return [key, ...(p.letter && p.part !== undefined ? [`S${p.n}.${p.part}`] : []), ...(p.letter || p.part !== undefined ? [`S${p.n}`] : [])];
}

/** Film order: S2 < S2.1 < S2.2 < S2.10 < S2b < S3 < S10 (the same order a numeric localeCompare gives). Anything that is
 *  not a scene id sorts after the ids, by name. */
export function compareSceneIds(a: string, b: string): number {
  const x = parseSceneId(a), y = parseSceneId(b);
  if (!x || !y) return x ? -1 : y ? 1 : a.localeCompare(b, undefined, { numeric: true });
  // the number, then the readers' own natural order of folder names, so the two never disagree
  return x.n - y.n || a.localeCompare(b, 'en', { numeric: true });
}

/** A string for `new RegExp` that matches the id itself ("S2.1" → "S2\\.1"). */
export const reSceneId = (id: string): string => id.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

/** Folder id → shown name. A scene not listed shows its id. */
export type SceneNames = Record<string, string>;

/** The name the user sees for a scene: its shown name, else its id. */
export const sceneLabel = (names: SceneNames | undefined, id: string): string => (names && Object.hasOwn(names, id) ? names[id] : id);

/** Scenes in the order of their shown names (S2, S2.1, S3); the list itself when the film has no names. */
export const byShownName = <T extends { id: string }>(list: readonly T[], names: SceneNames | undefined): T[] =>
  names && Object.keys(names).length ? [...list].sort((a, b) => compareSceneIds(sceneLabel(names, a.id), sceneLabel(names, b.id))) : [...list];

/** For Alma: "S2.1 (folder S7)" where the name differs, else the id. */
export const sceneBoth = (names: SceneNames | undefined, id: string): string => {
  const n = sceneLabel(names, id);
  return n === id ? id : `${n} (folder ${id})`;
};

/** Every scene id that stands as a word in a shown text ("S7 · take 1 · shot 2", "S7:3a", "S7 shot 1") put as its
 *  shown name; ids inside a file or folder name ("FIX-call-S7", "S7-take1", ".../S7/...") are left. One pass, so a name
 *  that is another scene's id is never translated twice. */
export function sceneText(names: SceneNames | undefined, text: string, both?: boolean): string;
export function sceneText(names: SceneNames | undefined, text: string | undefined, both?: boolean): string | undefined;
export function sceneText(names: SceneNames | undefined, text: string | undefined, both = false): string | undefined {
  if (!text || !names) return text;
  const keys = Object.keys(names);
  if (!keys.length) return text;
  const re = new RegExp(`(?<![A-Za-z0-9._/-])(${keys.sort((a, b) => b.length - a.length).map(reSceneId).join('|')})(?![A-Za-z0-9_/-]|\\.\\d)`, 'g');
  return text.replace(re, (id: string) => (both ? sceneBoth(names, id) : names[id] ?? id));
}

/** sceneText for Alma: each id that has a name as "S2.1 (folder S7)", so she and the user speak of the same scene. */
export const sceneTextBoth = (names: SceneNames | undefined, text: string): string => sceneText(names, text, true);

/** A scene-names record as read from the file, checked against the film's scene ids: every key a scene of the film,
 *  every name a scene-id-like word ("S2.1"), unique in the film, not the folder id of another scene. A bad record is
 *  dropped whole (the folder ids show), with one plain sentence saying why. */
export function checkSceneNames(raw: unknown, ids: readonly string[]): { names: SceneNames; problem?: string } {
  if (raw === undefined) return { names: {} };
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return { names: {}, problem: 'it is not a { "S7": "S2.1" } object' };
  const names: SceneNames = {};
  const seen = new Map<string, string>();
  for (const [id, v] of Object.entries(raw as Record<string, unknown>)) {
    if (!ids.includes(id)) return { names: {}, problem: `"${id}" is not a scene folder of the film` };
    if (typeof v !== 'string' || !v.trim()) return { names: {}, problem: `the name of ${id} is not a word` };
    const name = v.trim();
    if (!SCENE_ID.test(name)) return { names: {}, problem: `"${name}" (for ${id}) is not a scene name like S2.1` };
    if (name !== id && ids.includes(name)) return { names: {}, problem: `"${name}" (for ${id}) is the folder id of another scene` };
    const other = seen.get(name);
    if (other) return { names: {}, problem: `"${name}" is given to both ${other} and ${id}` };
    seen.set(name, id);
    if (name !== id) names[id] = name;
  }
  return { names };
}
