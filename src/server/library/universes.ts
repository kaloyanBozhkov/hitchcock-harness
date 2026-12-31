// The owner's universes (<library>/universes/<id>/universe.json, src/lib/universe.ts). Read here only: studio/tools/blender/universe.py is the one
// that writes them, and the app runs it (workshop/actions.ts). Its README section has the rules of the file; the two answer alike by
// studio/tools/blender/fixtures/universe-cases.json. A file that can't be read is left out, and named. A character, a moment or a logo that is gone is skipped.
import { promises as fs } from 'node:fs';
import path from 'node:path';
import { projectName } from '../../lib/project';
import { UNIVERSE_NAME_MAX, type Brand, type BrokenUniverse, type Universe } from '../../lib/universe';
import { isFile } from '../actions/writes';
import { asRecord, asString } from '../films/util';
import { modelsRoot } from './models';
import { readJson } from './sources';
import { LIBRARY_ID, libraryRoot, mediaPath } from './store';

export const universesRoot = (): string => path.join(libraryRoot(), 'universes');

type Rule = (v: unknown) => boolean;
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
const KEYS: Record<string, Rule> = { format: (v) => v === 1, id, name, was: each(name), style: id, characters: each(id), moments: each(id), brand: (v) => !!asRecord(v) };

/** What is wrong with a file of the folder `folder`; undefined when it can be read. */
function wrong(u: Record<string, unknown> | undefined, folder: string): string | undefined {
  if (!u) return 'it is no universe';
  const odd = (x: Record<string, unknown>, rules: Record<string, Rule>, at = ''): string | undefined => Object.keys(x).filter((k) => !Object.hasOwn(rules, k) || !rules[k](x[k])).map((k) => `${at}${k} is not as it should be`)[0];
  const missing = ['format', 'id', 'name'].find((k) => u[k] === undefined);
  if (missing) return `${missing} is missing`;
  const brand = asRecord(u.brand) ?? {};
  return odd(u, KEYS) ?? odd(brand, BRAND, 'brand.') ?? (u.id !== folder ? 'its id is not the name of its folder' : undefined)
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

export async function readUniverses(): Promise<{ universes: Universe[]; broken: BrokenUniverse[] }> {
  const root = universesRoot();
  const folders = (await fs.readdir(/*turbopackIgnore: true*/ root, { withFileTypes: true }).catch(() => [])).filter((d) => (d.isDirectory() || d.isSymbolicLink()) && LIBRARY_ID.test(d.name)).sort((a, b) => (a.name < b.name ? -1 : 1));
  const there = async (list: string[], file: (x: string) => string): Promise<string[]> => { const has = await Promise.all(list.map((x) => isFile(file(x)))); return list.filter((_, i) => has[i]); };
  const read = await Promise.all(folders.map(async (d): Promise<Universe | BrokenUniverse> => {
    const folder = d.name;
    if (d.isSymbolicLink()) return { id: folder, why: 'its folder is a link to another place' };
    let u: Record<string, unknown> | undefined;
    try {
      u = asRecord(JSON.parse(utf8.decode(await fs.readFile(path.join(/*turbopackIgnore: true*/ root, folder, 'universe.json')))));
    } catch (e) {
      return { id: folder, why: e instanceof SyntaxError ? 'it is no JSON' : (e as NodeJS.ErrnoException).code === 'ERR_ENCODING_INVALID_ENCODED_DATA' ? 'it is not UTF-8' : (e as NodeJS.ErrnoException).code === 'ENOENT' ? 'it has no universe.json' : (e as Error).message };
    }
    const why = wrong(u, folder);
    if (why) return { id: folder, why };
    const x = u as unknown as Raw;
    const [characters, moments] = await Promise.all([
      there(x.characters ?? [], (m) => path.join(/*turbopackIgnore: true*/ modelsRoot(), m, 'meta.json')),
      there(x.moments ?? [], cardOf),
    ]);
    return { id: x.id, name: x.name, was: x.was ?? [], ...(x.style ? { style: x.style } : {}), characters, moments, brand: await brandOf(x, moments) };
  }));
  return { universes: read.filter((u): u is Universe => !('why' in u)), broken: read.filter((u): u is BrokenUniverse => 'why' in u) };
}
