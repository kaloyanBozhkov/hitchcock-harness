// The owner's universes (<library>/universes/<id>/universe.json, src/lib/universe.ts). Read here only: studio/tools/blender/universe.py is the one
// that writes them, and the app runs it (workshop/actions.ts). Its README section has the rules of the file; the two answer alike by
// studio/tools/blender/fixtures/universe-cases.json. A file that can't be read is left out, and named. A character or a moment that is gone is skipped.
import { promises as fs } from 'node:fs';
import path from 'node:path';
import { projectName } from '../../lib/project';
import { UNIVERSE_NAME_MAX, type BrokenUniverse, type Universe } from '../../lib/universe';
import { isFile } from '../actions/writes';
import { asRecord } from '../films/util';
import { modelsRoot } from './models';
import { LIBRARY_ID, libraryRoot } from './store';

export const universesRoot = (): string => path.join(libraryRoot(), 'universes');

type Rule = (v: unknown) => boolean;
const text = (most: number): Rule => (v) => typeof v === 'string' && v.length > 0 && [...v].length <= most;
const like = (re: RegExp): Rule => (v) => typeof v === 'string' && re.test(v);
const id = like(LIBRARY_ID);
const name: Rule = (v) => typeof v === 'string' && text(UNIVERSE_NAME_MAX)(v) && projectName(v) === v;
/** A list of such things, each once. */
const each = (rule: Rule): Rule => (v) => Array.isArray(v) && v.every(rule) && new Set(v.map((x) => JSON.stringify(x))).size === v.length;
const colour: Rule = (v) => { const c = asRecord(v); return !!c && Object.keys(c).length === 2 && text(40)(c.name) && like(/^#[0-9A-Fa-f]{6}$/)(c.hex); };

const BRAND: Record<keyof Universe['brand'], Rule> = {
  web: (v) => text(200)(v) && like(/^(https?:\/\/)?[a-z0-9-]+(\.[a-z0-9-]+)+(:\d+)?(\/\S*)?$/i)(v),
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

export async function readUniverses(): Promise<{ universes: Universe[]; broken: BrokenUniverse[] }> {
  const root = universesRoot();
  const ids = (await fs.readdir(/*turbopackIgnore: true*/ root, { withFileTypes: true }).catch(() => [])).filter((d) => d.isDirectory() && LIBRARY_ID.test(d.name)).map((d) => d.name).sort();
  const there = async (list: string[], file: (x: string) => string): Promise<string[]> => { const has = await Promise.all(list.map((x) => isFile(file(x)))); return list.filter((_, i) => has[i]); };
  const read = await Promise.all(ids.map(async (folder): Promise<Universe | BrokenUniverse> => {
    let u: Record<string, unknown> | undefined;
    try {
      u = asRecord(JSON.parse(await fs.readFile(path.join(/*turbopackIgnore: true*/ root, folder, 'universe.json'), 'utf8')));
    } catch (e) {
      return { id: folder, why: e instanceof SyntaxError ? 'it is no JSON' : (e as NodeJS.ErrnoException).code === 'ENOENT' ? 'it has no universe.json' : (e as Error).message };
    }
    const why = wrong(u, folder);
    if (why) return { id: folder, why };
    const x = u as unknown as Partial<Universe> & Pick<Universe, 'id' | 'name'>;
    const [characters, moments] = await Promise.all([
      there(x.characters ?? [], (m) => path.join(/*turbopackIgnore: true*/ modelsRoot(), m, 'meta.json')),
      there(x.moments ?? [], (m) => path.join(/*turbopackIgnore: true*/ libraryRoot(), 'moments', m, 'card.json')),
    ]);
    return { id: x.id, name: x.name, was: x.was ?? [], ...(x.style ? { style: x.style } : {}), characters, moments, brand: x.brand ?? {} };
  }));
  return { universes: read.filter((u): u is Universe => !('why' in u)), broken: read.filter((u): u is BrokenUniverse => 'why' in u) };
}
