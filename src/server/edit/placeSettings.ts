// harness/place-engine.json: the placing engine per film, kept in the harness's own folder, keyed by the film, as
// alma-model.json is; never in the film's folder.
//   { "<film>": { "on": false } }
// On is the default (no entry, or no `on: false`): every take of the film is filed by the engine once it is cut (and
// again when its words arrive), and GET …/shots sends each take's record. `since`, when a film was turned on again
// after being off: only the takes that land after it are filed by themselves, the takes before it by
// `npm run take-place:apply`. Off (`on: false`): the app files takes by their own order only and writes nothing for
// the engine. Changed by `npm run take-place:switch -- --film <slug> --on|--off`, never by the page.
import { mkdir, readFile, rename, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { harnessConfig } from '../config';
import type { EngineName } from './placing';

export interface PlaceSettings { on: boolean; since?: number; engine: EngineName }
/** On for every film, every take filed (`since` 0). */
export const PLACE_DEFAULTS: PlaceSettings = { on: true, since: 0, engine: 'v4' };

const file = () => path.join(harnessConfig().harnessDir, 'place-engine.json');
let chain: Promise<unknown> = Promise.resolve();

async function readAll(): Promise<Record<string, Partial<PlaceSettings>>> {
  try {
    const v: unknown = JSON.parse(await readFile(file(), 'utf8'));
    return v && typeof v === 'object' && !Array.isArray(v) ? (v as Record<string, Partial<PlaceSettings>>) : {};
  } catch {
    return {};
  }
}

/** The film's settings, read leniently: on unless its entry says `on: false`. In sample-data mode the sample films are
 *  on and their takes' records come from the fixtures (fixtures/place.ts); nothing is read. */
export async function placeSettingsOf(film: string): Promise<PlaceSettings> {
  if (process.env.MOCK === 'boards') {
    const { MOCK_PLACE_FILMS } = await import('@/fixtures/place');
    return MOCK_PLACE_FILMS.includes(film) ? PLACE_DEFAULTS : { ...PLACE_DEFAULTS, on: false };
  }
  const e = (await readAll())[film];
  if (!e || typeof e !== 'object') return PLACE_DEFAULTS;
  if (e.on === false) return { on: false, engine: PLACE_DEFAULTS.engine };
  return { on: true, engine: PLACE_DEFAULTS.engine, since: typeof e.since === 'number' ? e.since : 0 };
}

/** Turn the engine on or off for a film; `since` is set when it is turned on again after being off. */
export function setPlaceSettings(film: string, change: Partial<PlaceSettings>): Promise<PlaceSettings> {
  const run = chain.then(async () => {
    const all = await readAll();
    const cur = all[film] ?? {};
    const next: Partial<PlaceSettings> = { ...cur, ...change };
    if (change.on === true && cur.on === false) next.since = Date.now();
    if (change.on === false) delete next.since;
    all[film] = next;
    await mkdir(path.dirname(file()), { recursive: true });
    const tmp = `${file()}.${process.pid}.tmp`;
    await writeFile(tmp, `${JSON.stringify(all, null, 2)}\n`);
    await rename(tmp, file());
    return placeSettingsOf(film);
  });
  chain = run.catch(() => undefined);
  return run;
}

/** A new film's entry: on, with the default engine named in it, so a later change of the default does not
 *  move it. A film that already has an entry keeps it. Never throws: a film is made without it, with one log line. */
export async function placeOnForNewFilm(film: string): Promise<PlaceSettings | undefined> {
  try {
    if ((await readAll())[film]) return undefined;
    return await setPlaceSettings(film, { on: true, engine: PLACE_DEFAULTS.engine });
  } catch (e) {
    console.log(`[harness] place engine: could not turn it on for the new film ${film} (${String(e)}); turn it on with npm run take-place:switch -- --film ${film} --on`);
    return undefined;
  }
}
