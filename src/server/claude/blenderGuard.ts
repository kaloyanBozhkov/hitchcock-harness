// The Blender guard (scripts/blender-code-guard-hook.py): Blender MCP's execute_blender_code runs any Python inside the
// owner's live Blender, and the MCP server is set up for the whole user, so every Alma could reach it. So every start
// carries the guard (almaSettings.ts), and the hook reads the folders Blender may use from her environment
// (HARNESS_BLENDER_ROOTS): a film on Blender (its film line or any scene line) and the library thread (the Workshop) get
// their folders and the guard's rules; any other thread gets no variable, so the hook refuses every Blender tool there
// and her environment is as it was. The hook's command names its log, <harnessDir>/blender-guard.log (almaSettings.ts),
// so one settings file still serves every film. HARNESS_BLENDER_GUARD=off in .env.local leaves the guard out of every
// start. Read at each Alma start: a film switched to Blender while its Alma runs gets its folders at her next start.
// The same read says which threads are on Blender for the default model (model.ts), with the guard on or off, and in which of
// the owner's universes a Blender film is (src/lib/universe.ts), for her standing text.
import { promises as fsp } from 'node:fs';
import path from 'node:path';
import { briefProject } from '../../lib/project';
import { universeOf } from '../../lib/universe';
import { briefVideo, type FilmVideo } from '../../lib/video';
import { harnessConfig, studioDir } from '../config';
import { filmFolder } from '../films/folder';
import { readUniverses } from '../library/universes';

type Env = Record<string, string | undefined>;

/** The variable the hook reads the allowed folders from: a JSON array of absolute paths, "*" one folder. */
export const ROOTS_VAR = 'HARNESS_BLENDER_ROOTS';

/** The guard is on unless HARNESS_BLENDER_GUARD=off. */
export function blenderGuardOn(env: Env = process.env): boolean {
  return env.HARNESS_BLENDER_GUARD?.trim() !== 'off';
}

export interface RootsDeps {
  folder?: (slug: string) => Promise<string | undefined>;
  readBrief?: (folder: string) => Promise<string | undefined>;
  studio?: string;
  library?: string;
}

const readBriefMd = (folder: string): Promise<string | undefined> => fsp.readFile(path.join(folder, 'brief.md'), 'utf8').catch(() => undefined);

/** A film's folder and its route from its brief, read now; undefined for the library thread, no folder, or a brief that
 *  cannot be read or has no Video line. */
async function routeOf(film: string, deps: RootsDeps): Promise<{ folder: string; brief: string; video: FilmVideo } | undefined> {
  if (film === 'library') return undefined;
  const folder = await (deps.folder ?? filmFolder)(film);
  const brief = folder ? await (deps.readBrief ?? readBriefMd)(folder) : undefined;
  const video = brief === undefined ? undefined : briefVideo(brief);
  return folder && brief !== undefined && video ? { folder, brief, video } : undefined;
}

/** Whether the film itself is made in Blender: its own Video line, not a scene's. A film with one Blender scene line stays
 *  Higgsfield's, as its pages have it. */
export async function isBlenderFilm(film: string, deps: RootsDeps = {}): Promise<boolean> {
  return (await routeOf(film, deps))?.video.backend === 'blender';
}

/** The universe a Blender film is in, by its brief's Project line, and the film's folder; undefined for a film in none and for every other thread. */
export async function blenderFilmUniverse(film: string, deps: RootsDeps = {}): Promise<{ name: string; folder: string } | undefined> {
  const route = await routeOf(film, deps);
  const project = route?.video.backend === 'blender' ? briefProject(route.brief) : undefined;
  const universe = project && universeOf(project, (await readUniverses()).universes);
  return universe ? { name: universe.name, folder: route!.folder } : undefined;
}

/** The folders Blender may use from this thread: the library thread's, a Blender film's, else undefined (the hook then
 *  refuses every Blender tool). There is no film state at a start, so the brief is read here, through the same
 *  briefVideo every reader uses; a brief that cannot be read is not Blender. */
export async function blenderRoots(film: string, deps: RootsDeps = {}): Promise<string[] | undefined> {
  const studio = deps.studio ?? studioDir();
  const library = deps.library ?? harnessConfig().library ?? path.join(harnessConfig().driveRoot, 'library');
  const shared = [path.join(studio, 'scratch.nosync'), path.join(library, 'models')];
  if (film === 'library') return shared;
  const route = await routeOf(film, deps);
  if (!route || (route.video.backend !== 'blender' && !Object.values(route.video.scenes).some((x) => x.backend === 'blender'))) return undefined;
  const { folder } = route;
  return [path.join(folder, 'blender'), path.join(folder, 'cast', '*', 'model'), ...shared];
}

/** Alma's environment with the allowed folders when there are any, and without the variable otherwise (so a thread
 *  that is not on Blender starts with the environment it always had). */
export function withBlenderEnv<E extends Env>(env: E, roots: string[] | undefined): E {
  const e: Env = env;
  delete e[ROOTS_VAR];
  if (roots) e[ROOTS_VAR] = JSON.stringify(roots);
  return env;
}
