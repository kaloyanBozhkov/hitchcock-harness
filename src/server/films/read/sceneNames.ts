// The film's shown scene names: `<film>/harness/scene-names.json`, { "<folder id>": "<shown name>" }, written
// by Alma with `npm run scene-names` (scripts/scene-names.ts), never by hand. Read with the film's other records and
// carried in FilmState.sceneNames; checked against the film's scene folders (lib/scene-id.ts checkSceneNames). A bad
// record is ignored whole, with one plain warning in the server log (once per film and content), never a crash.
//
// Test only: HARNESS_SCENE_NAMES_TEST=<file> holding { "<film slug>": { "S7": "S2.1" } } stands in for those films'
// own records (and gives sample films under MOCK=boards theirs), so the names can be seen without writing in a film.
import { promises as fs, readFileSync } from 'node:fs';
import path from 'node:path';
import { checkSceneNames, SCENE_PLAIN, type SceneNames } from '@/lib/scene-id';

export const sceneNamesFile = (filmDir: string): string => path.join(filmDir, 'harness', 'scene-names.json');

const said = ((globalThis as unknown as { __hhSceneNamesSaid?: Set<string> }).__hhSceneNamesSaid ??= new Set());
const sayOnce = (key: string, msg: string): void => {
  if (said.has(key)) return;
  said.add(key);
  console.warn(msg);
};

/** The test record for a film, when HARNESS_SCENE_NAMES_TEST names one; undefined otherwise. */
export function testSceneNames(slug: string): unknown {
  const f = process.env.HARNESS_SCENE_NAMES_TEST;
  if (!f) return undefined;
  try {
    const all = JSON.parse(readFileSync(f, 'utf8')) as Record<string, unknown>;
    return all && typeof all === 'object' ? all[slug] : undefined;
  } catch {
    return undefined;
  }
}

/** The raw record: the test one, else the film's file; undefined when there is none. `problem` when it does not read. */
export async function readSceneNamesRaw(slug: string, filmDir: string): Promise<{ raw?: unknown; problem?: string }> {
  const t = testSceneNames(slug);
  if (t !== undefined) return { raw: t };
  let text: string;
  try {
    text = await fs.readFile(sceneNamesFile(filmDir), 'utf8');
  } catch {
    return {};
  }
  try {
    return { raw: JSON.parse(text) };
  } catch {
    return { problem: 'it is not valid JSON' };
  }
}

/** The film's scene names, checked against its scene ids; {} when there is no record or a bad one. */
export async function readSceneNames(slug: string, filmDir: string, ids: readonly string[]): Promise<SceneNames> {
  const r = await readSceneNamesRaw(slug, filmDir);
  const { names, problem } = r.problem ? { names: {}, problem: r.problem } : checkSceneNames(r.raw, ids);
  if (problem) sayOnce(`${slug}:${problem}`, `[scene names] ${slug}: harness/scene-names.json is ignored, the folder ids show: ${problem}.`);
  return names;
}

/** The scene folders of a film, as the scene reader finds them (blocks/ or generations/, "S2", "S2.1"). */
export async function sceneDirs(filmDir: string): Promise<string[]> {
  const out: string[] = [];
  for (const root of ['blocks', 'generations']) {
    const names = await fs.readdir(/*turbopackIgnore: true*/ path.join(/*turbopackIgnore: true*/ filmDir, root), { withFileTypes: true }).catch(() => []);
    for (const e of names) if ((e.isDirectory() || e.isSymbolicLink()) && SCENE_PLAIN.test(e.name) && !out.includes(e.name)) out.push(e.name);
  }
  return out;
}

const kept = ((globalThis as unknown as { __hhSceneNamesKept?: Map<string, { at: number; names: SceneNames }> }).__hhSceneNamesKept ??= new Map());

/** A film's scene names without reading its whole state (the bell's lines across every film): kept a few seconds. */
export async function sceneNamesOfFilm(slug: string, filmDir: string): Promise<SceneNames> {
  const k = kept.get(slug);
  if (k && Date.now() - k.at < 5000) return k.names;
  const names = await readSceneNames(slug, filmDir, await sceneDirs(filmDir));
  kept.set(slug, { at: Date.now(), names });
  return names;
}
