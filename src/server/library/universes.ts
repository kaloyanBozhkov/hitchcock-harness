// The owner's universes (<library>/universes/<id>/universe.json, src/lib/universe.ts). Read here only: studio/tools/blender/universe.py is the one
// that writes them, and the app runs it (workshop/actions.ts). Its README section has the rules of the file; the two answer alike by
// studio/tools/blender/fixtures/universe-cases.json. A file that can't be read is left out, and named. A character, a moment or a logo that is gone is skipped.
import { promises as fs, type Dirent } from 'node:fs';
import path from 'node:path';
import { isHow } from '../../lib/how';
import { projectName } from '../../lib/project';
import { NARRATOR, UNIVERSE_NAME_MAX, type Brand, type BrokenUniverse, type Universe } from '../../lib/universe';
import { isFile } from '../actions/writes';
import { asRecord, asString } from '../films/util';
import { modelsRoot } from './models';
import { readJson } from './sources';
import { LIBRARY_ID, libraryRoot, mediaPath } from './store';

export const universesRoot = (): string => path.join(libraryRoot(), 'universes');

export type Rule = (v: unknown) => boolean;
/** The first key of a file that is missing, or not by its rule (a post's file has such rules too: posts.ts). */
export function oddKey(x: Record<string, unknown>, rules: Record<string, Rule>, needed: string[], at = ''): string | undefined {
  const missing = needed.find((k) => x[k] === undefined);
  if (missing) return `${at}${missing} is missing`;
  const odd = Object.keys(x).find((k) => !Object.hasOwn(rules, k) || !rules[k](x[k]));
  return odd && `${at}${odd} is not as it should be`;
}
const text = (most: number): Rule => (v) => typeof v === 'string' && v.length > 0 && [...v].length <= most;
const like = (re: RegExp): Rule => (v) => typeof v === 'string' && re.test(v);
const id = like(LIBRARY_ID);
const name: Rule = (v) => typeof v === 'string' && text(UNIVERSE_NAME_MAX)(v) && projectName(v) === v;
/** One thing of a list, to tell it from the others: in whatever order its parts stand. */
const thing = (x: unknown): string => { const r = asRecord(x); return JSON.stringify(r ? Object.entries(r).sort() : x); };
/** A list of such things, each once. */
const each = (rule: Rule): Rule => (v) => Array.isArray(v) && v.every(rule) && new Set(v.map(thing)).size === v.length;
const colour: Rule = (v) => { const c = asRecord(v); return !!c && Object.keys(c).length === 2 && text(40)(c.name) && like(/^#[0-9A-Fa-f]{6}$/)(c.hex); };

const BRAND: Record<keyof Brand, Rule> = {
  web: (v) => text(200)(v) && like(/^(https?:\/\/)?[a-z0-9-]+(\.[a-z0-9-]+)+(:\d+)?(\/[!-~]*)?$/i)(v),
  colours: (v) => each(colour)(v) && (v as unknown[]).length >= 1 && (v as unknown[]).length <= 8,
  logo: like(/^[A-Za-z0-9][A-Za-z0-9._-]*\.(png|jpe?g|webp)$/i),
  outro: id,
  note: text(400),
};
const voices: Rule = (v) => { const all = asRecord(v); return !!all && Object.entries(all).every(([who, x]) => { const r = asRecord(x); return id(who) && !!r && id(r.voice) && Object.keys(r).every((k) => k === 'voice' || k === 'how') && (!('how' in r) || isHow(r.how)); }); };
const KEYS: Record<string, Rule> = { format: (v) => v === 1, id, name, was: each(name), style: id, characters: each(id), voices, moments: each(id), brand: (v) => !!asRecord(v) };

/** What is wrong with a file of the folder `folder`; undefined when it can be read. */
function wrong(u: Record<string, unknown> | undefined, folder: string): string | undefined {
  if (!u) return 'it is no universe';
  const brand = asRecord(u.brand) ?? {};
  return oddKey(u, KEYS, ['format', 'id', 'name']) ?? oddKey(brand, BRAND, [], 'brand.') ?? (u.id !== folder ? 'its id is not the name of its folder' : undefined)
    ?? (brand.outro !== undefined && !((u.moments ?? []) as unknown[]).includes(brand.outro) ? 'its outro is not one of its moments' : undefined);
}

/** The file, once nothing is wrong with it: its brand names a file in brand/ and one of its moments. */
type Raw = Pick<Universe, 'id' | 'name'> & Partial<Omit<Universe, 'brand'>> & { brand?: Omit<Brand, 'logo' | 'outro'> & { logo?: string; outro?: string } };
const cardOf = (moment: string): string => path.join(/*turbopackIgnore: true*/ libraryRoot(), 'moments', moment, 'card.json');

/** The brand as a page shows it. `moments`: those that are there. */
async function brandOf({ id: folder, brand: { logo, outro, ...rest } = {} }: Raw, moments: string[]): Promise<Brand> {
  const file = logo && path.join(/*turbopackIgnore: true*/ universesRoot(), folder, 'brand', logo);
  const st = file ? await fs.stat(file).catch(() => undefined) : undefined;
  return {
    ...rest, ...(file && st?.isFile() ? { logo: { path: mediaPath(file), v: Math.round(st.mtimeMs) } } : {}),
    ...(outro && moments.includes(outro) ? { outro: { id: outro, name: asString((await readJson(cardOf(outro)))?.name)?.trim() || outro } } : {}),
  };
}

/** As the tool reads it: a wrong byte, or a byte order mark, is no text of its own. */
const utf8 = new TextDecoder('utf-8', { fatal: true, ignoreBOM: true });

/** The folders under `root` that are, or should be, one thing each: a universe, a post. */
export const ownFolders = async (root: string): Promise<Dirent[]> => (await fs.readdir(/*turbopackIgnore: true*/ root, { withFileTypes: true }).catch(() => [])).filter((d) => (d.isDirectory() || d.isSymbolicLink()) && LIBRARY_ID.test(d.name)).sort((a, b) => (a.name < b.name ? -1 : 1));

/** The JSON file in such a folder, with its bytes; or why it can't be read. */
export async function ownFile(root: string, d: Dirent, name: string): Promise<{ data?: Record<string, unknown>; bytes: Buffer } | string> {
  if (d.isSymbolicLink()) return 'its folder is a link to another place';
  try {
    const bytes = await fs.readFile(path.join(/*turbopackIgnore: true*/ root, d.name, name));
    return { data: asRecord(JSON.parse(utf8.decode(bytes))), bytes };
  } catch (e) {
    return e instanceof SyntaxError ? 'it is no JSON' : (e as NodeJS.ErrnoException).code === 'ERR_ENCODING_INVALID_ENCODED_DATA' ? 'it is not UTF-8' : (e as NodeJS.ErrnoException).code === 'ENOENT' ? `it has no ${name}` : (e as Error).message;
  }
}

export async function readUniverses(): Promise<{ universes: Universe[]; broken: BrokenUniverse[] }> {
  const root = universesRoot();
  const folders = await ownFolders(root);
  const there = async (list: string[], file: (x: string) => string): Promise<string[]> => { const has = await Promise.all(list.map((x) => isFile(file(x)))); return list.filter((_, i) => has[i]); };
  const read = await Promise.all(folders.map(async (d): Promise<Universe | BrokenUniverse> => {
    const folder = d.name;
    const file = await ownFile(root, d, 'universe.json');
    const why = typeof file === 'string' ? file : wrong(file.data, folder);
    if (typeof file === 'string' || why) return { id: folder, why: why! };
    const x = file.data as unknown as Raw;
    const [characters, moments] = await Promise.all([
      there(x.characters ?? [], (m) => path.join(/*turbopackIgnore: true*/ modelsRoot(), m, 'meta.json')),
      there(x.moments ?? [], cardOf),
    ]);
    return { id: x.id, name: x.name, was: x.was ?? [], ...(x.style ? { style: x.style } : {}), characters, voices: Object.fromEntries(Object.entries(x.voices ?? {}).filter(([who]) => who === NARRATOR || characters.includes(who))), moments, brand: await brandOf(x, moments) };
  }));
  return { universes: read.filter((u): u is Universe => !('why' in u)), broken: read.filter((u): u is BrokenUniverse => 'why' in u) };
}
