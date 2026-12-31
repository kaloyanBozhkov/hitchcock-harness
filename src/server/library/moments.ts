// The moments (studio/moments/<id>/card.json, and the owner's own in <library>/moments/<id>/, which win by name): things that worked in a film,
// each with what it says, when to use it, and a short clip that lies in the library only. Read for the library's page; the studio's
// tools/blender/moment.py writes and checks them. A card that can't be read is left out, and named.
import { promises as fs } from 'node:fs';
import path from 'node:path';
import { harnessConfig } from '../config';
import { asNumber, asRecord, asString } from '../films/util';
import { mediaPath } from './store';
import { readUniverses } from './universes';

export interface Beat { what: string; seconds?: number[]; moment?: string }
export interface Moment {
  id: string;
  name: string;
  /** effect: a call. story: beats, an order of shots. */
  kind: 'effect' | 'story';
  means: string;
  says: string[];
  when: string;
  not?: string;
  /** The call, for whoever builds a scene. An effect without one was made for one film so far. */
  use?: string;
  /** More for them, in words. */
  build?: string;
  knobs: { name: string; does: string }[];
  beats: Beat[];
  /** The shortest and the longest it is good at. */
  seconds?: number[];
  sound?: string;
  needs: string[];
  goes_with: string[];
  /** The owner's own, not the app's. */
  own?: true;
  /** The name of the universe it is only for: one of the owner's own on that one's list. */
  universe?: string;
  /** For the media route; `v` changes with the file. */
  clip?: { path: string; v: number; bytes: number; /** How long it is. */ seconds?: number; /** It has none to hear. */ silent?: true };
}
export interface MomentShelf { moments: Moment[]; /** Cards that can't be read, and why. */ broken: { id: string; why: string }[] }

const ID = /^[a-z0-9]+(-[a-z0-9]+)*$/;
const MOST_BYTES = 64 * 1024;

const texts = (x: unknown, what: string): string[] => {
  if (x === undefined) return [];
  if (!Array.isArray(x) || !x.every((t) => typeof t === 'string')) throw new Error(`${what}: a list of words was expected`);
  return x as string[];
};
const span = (x: unknown): number[] | undefined => {
  if (x === undefined) return undefined;
  if (!Array.isArray(x) || !x.length || x.length > 2 || !x.every((n) => typeof n === 'number' && Number.isFinite(n) && n >= 0)) throw new Error('seconds: one or two numbers were expected');
  return x as number[];
};
const rows = (x: unknown, what: string): Record<string, unknown>[] => {
  if (x === undefined) return [];
  if (!Array.isArray(x) || !x.every((r) => asRecord(r))) throw new Error(`${what}: a list was expected`);
  return x as Record<string, unknown>[];
};

function cardOf(id: string, text: string): Moment {
  let c: Record<string, unknown> | undefined;
  try { c = asRecord(JSON.parse(text)); } catch { /* said below */ }
  if (!c) throw new Error('it is no JSON');
  const need = (k: string): string => { const s = asString(c[k])?.trim(); if (!s) throw new Error(`${k} is missing`); return s; };
  const may = (k: string): string | undefined => (c[k] === undefined ? undefined : need(k));
  if (c.format !== 1) throw new Error('its format is not 1');
  // the folder's name is what every other card and the tool call it by
  if (need('id') !== id) throw new Error('its id is not the name of its folder');
  const kind = need('kind');
  if (kind !== 'effect' && kind !== 'story') throw new Error('kind is neither effect nor story');
  return {
    id, kind, name: need('name'), means: need('means'), when: need('when'), says: texts(c.says, "says"), not: may('not'), use: may('use'), build: may('build'), sound: may('sound'),
    knobs: rows(c.knobs, 'knobs').map((k) => ({ name: asString(k.name) ?? '', does: asString(k.does) ?? '' })).filter((k) => k.name && k.does),
    beats: rows(c.beats, 'beats').map((b) => ({ what: asString(b.what) ?? '', seconds: span(b.seconds), moment: asString(b.moment) })).filter((b) => b.what),
    seconds: span(c.seconds), needs: texts(c.needs, 'needs'), goes_with: texts(c.goes_with, 'goes_with'),
  };
}

/** What clip.json says of the clip's length and sound; nothing else of it is shown: it names a video, and a title can be private. */
async function aboutClip(file: string): Promise<{ seconds?: number; silent?: true }> {
  let c: Record<string, unknown> | undefined;
  try { c = asRecord(JSON.parse(await fs.readFile(file, 'utf8'))); } catch { /* it may not be there */ }
  const seconds = asNumber(c?.seconds);
  return { ...(seconds && seconds > 0 ? { seconds } : {}), ...(c?.sound === false ? { silent: true as const } : {}) };
}

const folders = async (dir: string): Promise<string[]> => (await fs.readdir(dir, { withFileTypes: true }).catch(() => [])).filter((d) => d.isDirectory() && ID.test(d.name)).map((d) => d.name);

export async function readMoments(): Promise<MomentShelf> {
  const { filmRepo, library = path.join(/*turbopackIgnore: true*/ filmRepo, 'assets', 'library') } = harnessConfig();
  const [shipped, own] = [path.join(/*turbopackIgnore: true*/ filmRepo, 'moments'), path.join(/*turbopackIgnore: true*/ library, 'moments')];
  const [ours, theirs, { universes }] = await Promise.all([folders(shipped), folders(own), readUniverses()]);
  const only = new Map(universes.flatMap((u) => u.moments.map((m) => [m, u.name])));
  const broken: MomentShelf['broken'] = [];
  const read = async (id: string): Promise<Moment | undefined> => {
    // the library's folder of a shipped moment has its clip, and most often no card
    for (const dir of [own, shipped]) {
      const file = path.join(dir, id, 'card.json');
      const st = await fs.lstat(file).catch(() => undefined);
      if (!st) continue;
      try {
        if (!st.isFile()) throw new Error('it is no plain file');
        if (st.size > MOST_BYTES) throw new Error('it is too large for a card');
        const clip = path.join(own, id, 'clip.mp4');
        const cs = await fs.lstat(clip).catch(() => undefined);
        return { ...cardOf(id, await fs.readFile(file, 'utf8')), ...(dir === own ? { own: true as const, ...(only.has(id) ? { universe: only.get(id) } : {}) } : {}), ...(cs?.isFile() && cs.size ? { clip: { path: mediaPath(clip), v: Math.round(cs.mtimeMs), bytes: cs.size, ...(await aboutClip(path.join(own, id, 'clip.json'))) } } : {}) };
      } catch (e) { broken.push({ id, why: (e as Error).message }); return undefined; }
    }
    return undefined;
  };
  const moments = (await Promise.all([...new Set([...ours, ...theirs])].sort().map(read))).filter((m) => m !== undefined);
  return { moments, broken: broken.sort((a, b) => a.id.localeCompare(b.id)) };
}
