// Library models: <library>/models/<id>/ with meta.json, source/ and one folder per version, v<N>/ (the .blend, the
// .glb, model.json, notes-v<N>.md, review/). A model is made in rounds, one version each. A version is open until it is
// handed in; from then on it is locked and every change goes into v<N+1>. An approved version is a locked one the
// owner approved; it stays approved, and films pin it. The rule's one home: studio/tools/blender/README.md, Library
// models. studio/tools/blender/model.py makes a model, gives the folder to write into and hands a version in; the app
// reads models here and records the owner's two actions: notes (the next round) and approve, which is the owner's only
// (no shell command makes it). Status and the approved version are derived, never stored: modelState, the same rule as
// model.py's model_state (one shared fixture, studio/tools/blender/fixtures/model-states.json).
// Not a LibraryKind: models are not in listLibrary or the Library page (the Workshop shows them).
import { promises as fs } from 'node:fs';
import path from 'node:path';
import { harnessConfig } from '../config';
import { driveConnected } from '../actions/film';
import { isDir, isFile, type Writer } from '../actions/writes';
import { realInside } from './save';
import { readJson } from './sources';
import { LibraryUnavailable, libraryRoot } from './store';

export type ModelType = 'character' | 'prop';
export type ModelStatus = 'draft' | 'in review' | 'approved';

export interface ModelRound {
  n: number;
  at: string;                   // UTC, …Z
  by: 'owner' | 'alma';
  asked: string;                // the brief (round 1) or the notes
  start?: 'build' | 'generate' | 'refine';
  v?: number;                   // v and handed: set together by model.py hand-in
  handed?: string;
}

export interface ModelMeta {
  id: string;
  kind: 'model';
  name: string;
  type: ModelType;
  style: string;
  made: string;
  rounds: ModelRound[];
  approvals: { v: number; at: string; by: 'owner' }[];
  tags?: string[];
  note?: string;
}

export interface ModelState {
  status: ModelStatus;
  lockedThrough: number;        // the latest version handed in (0: none); every version up to it is locked
  open: number | null;          // the version being made, when its folder is there and the last round is open
  approved: number | null;      // the latest approval made
  approvedVersions: number[];
  castable: boolean;
}

export interface ModelVersion {
  v: number;
  locked: boolean;
  approved: boolean;
  record?: Record<string, unknown>;   // model.json
  files: string[];                    // names under v<N>/, review/ included
}

export interface ModelEntry extends ModelState { meta: ModelMeta; dir: string; versions: ModelVersion[] }

/** A refused change, in plain words: #38's routes answer it with its status (409, or 404 for no such model). */
export class ModelRefused extends Error {
  constructor(message: string, readonly status: 404 | 409 = 409) {
    super(message);
  }
}

const VERSION = /^v([1-9]\d*)$/;
const NOTES = 4000;

export function modelsRoot(): string {
  return path.join(libraryRoot(), 'models');
}

/** The derived state of a model, from its rounds, its approvals and the version folders there are. */
export function modelState(meta: Pick<ModelMeta, 'rounds' | 'approvals'>, versions: number[]): ModelState {
  const lockedThrough = Math.max(0, ...meta.rounds.map((r) => r.v ?? 0));
  const approvedVersions = [...new Set(meta.approvals.map((a) => a.v))].sort((a, b) => a - b);
  const last = meta.rounds[meta.rounds.length - 1];
  const status: ModelStatus = last.v === undefined ? 'draft' : approvedVersions.includes(last.v) ? 'approved' : 'in review';
  return {
    status,
    lockedThrough,
    open: status === 'draft' && versions.includes(lockedThrough + 1) ? lockedThrough + 1 : null,
    approved: meta.approvals.at(-1)?.v ?? null,
    approvedVersions,
    castable: meta.approvals.length > 0,
  };
}

/** The folder of a library id (getEntry's rule), or undefined. */
const folderOf = (id: string): string | undefined => (/^[a-z0-9][a-z0-9-]{0,120}$/.test(id) ? path.join(modelsRoot(), id) : undefined);

/** Enough of a meta.json to read it by (model.py check holds the whole rule). */
function isMeta(v: unknown, id: string): v is ModelMeta {
  const m = v as ModelMeta | undefined;
  return !!m && typeof m === 'object' && m.kind === 'model' && m.id === id && Array.isArray(m.rounds) && m.rounds.length > 0
    && m.rounds.every((r) => !!r && typeof r === 'object') && Array.isArray(m.approvals);
}

async function filesUnder(dir: string, rel = ''): Promise<string[]> {
  const out: string[] = [];
  for (const e of (await fs.readdir(path.join(dir, rel), { withFileTypes: true }).catch(() => [])).sort((a, b) => a.name.localeCompare(b.name))) {
    if (e.name.startsWith('.')) continue;
    const name = rel ? `${rel}/${e.name}` : e.name;
    if (e.isDirectory()) out.push(...(await filesUnder(dir, name)));
    else out.push(name);
  }
  return out;
}

async function entryOf(meta: ModelMeta, dir: string): Promise<ModelEntry> {
  const numbers = (await fs.readdir(dir).catch(() => [] as string[]))
    .map((n) => Number(VERSION.exec(n)?.[1]))
    .filter((n) => n > 0)
    .sort((a, b) => a - b);
  const have = (await Promise.all(numbers.map(async (v) => ((await isDir(path.join(dir, `v${v}`))) ? v : 0)))).filter(Boolean);
  const state = modelState(meta, have);
  const versions = await Promise.all(have.map(async (v): Promise<ModelVersion> => {
    const record = await readJson(path.join(dir, `v${v}`, 'model.json'));
    return { v, locked: v <= state.lockedThrough, approved: state.approvedVersions.includes(v), ...(record ? { record } : {}), files: await filesUnder(path.join(dir, `v${v}`)) };
  }));
  return { meta, dir, versions, ...state };
}

/** A model and the meta.json text it was read from (a write refuses a file that changed since). */
async function load(id: string): Promise<{ entry: ModelEntry; text: string } | undefined> {
  const dir = folderOf(id);
  if (!dir) return undefined;
  try {
    const text = await fs.readFile(path.join(dir, 'meta.json'), 'utf8');
    const meta: unknown = JSON.parse(text);
    return isMeta(meta, id) ? { entry: await entryOf(meta, dir), text } : undefined;
  } catch {
    return undefined;
  }
}

export async function getModel(id: string): Promise<ModelEntry | undefined> {
  return (await load(id))?.entry;
}

/** Every model, the newest round first; a folder without a readable meta.json is skipped. */
export async function listModels(): Promise<ModelEntry[]> {
  const names = (await fs.readdir(modelsRoot()).catch(() => [] as string[])).filter((n) => !n.startsWith('.'));
  const models = (await Promise.all(names.map(getModel))).filter((m): m is ModelEntry => !!m);
  const latest = (m: ModelEntry): string => m.meta.rounds[m.meta.rounds.length - 1].at;
  return models.sort((a, b) => latest(b).localeCompare(latest(a)) || a.meta.id.localeCompare(b.meta.id));
}

/** A file of a model under v<N>/ (any depth) or source/, for the Workshop's file route: no "..", no absolute path, and
 *  a symlink that leads out of the model's folder is refused. */
export async function modelFile(id: string, rel: string): Promise<string | undefined> {
  const parts = rel.split(/[\\/]/);
  if (path.isAbsolute(rel) || parts.length < 2 || parts.some((p) => !p || p === '.' || p === '..')) return undefined;
  if (parts[0] !== 'source' && !VERSION.test(parts[0])) return undefined;
  const dir = folderOf(id);
  if (!dir || !(await isFile(path.join(dir, 'meta.json')))) return undefined;
  const file = path.join(dir, ...parts);
  return (await isFile(file)) && (await realInside(file, dir)) ? file : undefined;
}

/** The model to change: refused when there is none, the library's drive being away named as such. */
async function toChange(id: string): Promise<{ entry: ModelEntry; text: string }> {
  const found = await load(id);
  if (found) return found;
  const root = libraryRoot();
  const onDrive = root.startsWith(harnessConfig().driveRoot + path.sep);
  if (onDrive ? !(await driveConnected()) : !(await isDir(path.dirname(root)))) throw new LibraryUnavailable();
  throw new ModelRefused(`no such model: ${id}`, 404);
}

const stamp = (): string => new Date().toISOString().replace(/\.\d{3}Z$/, 'Z');

/** Writes meta.json whole, once it still holds what was read (model.py writes it too), and logs it. */
async function save(entry: ModelEntry, before: string, meta: ModelMeta, w: Writer, note: string): Promise<ModelEntry> {
  const file = path.join(entry.dir, 'meta.json');
  if (!w.dryRun) {
    if ((await fs.readFile(file, 'utf8')) !== before) throw new ModelRefused('meta.json changed while the harness was writing to it; nothing written');
    const tmp = `${file}.harness-tmp`;
    await fs.writeFile(tmp, JSON.stringify(meta, null, 1) + '\n', { flag: 'wx' });
    await fs.rename(tmp, file);
  }
  await w.wrote(w.show(file), note);
  return entryOf(meta, entry.dir);
}

/** The owner's notes on the version in front of them: the next round, which model.py next gives its folder. Refused
 *  while a round is open (its version is not handed in yet). */
export async function addNotes(id: string, text: string, w: Writer): Promise<ModelEntry> {
  const { entry, text: before } = await toChange(id);
  const asked = text.trim();
  if (!asked || asked.length > NOTES) throw new ModelRefused(`notes are 1 to ${NOTES} characters`);
  const n = entry.meta.rounds.length + 1;
  if (entry.status === 'draft') throw new ModelRefused(`round ${n - 1} is open (v${entry.lockedThrough + 1} is not handed in yet); notes start the next round once it is`);
  return save(entry, before, { ...entry.meta, rounds: [...entry.meta.rounds, { n, at: stamp(), by: 'owner', asked }] }, w, `notes: round ${n}`);
}

/** The owner's approval of a handed-in version, any of them (an older one too); the latest approval made is the
 *  model's approved version. Only ever the owner's own click. */
export async function approveModel(id: string, v: number, w: Writer): Promise<ModelEntry> {
  const { entry, text: before } = await toChange(id);
  if (!Number.isInteger(v) || v < 1 || v > entry.lockedThrough) throw new ModelRefused(`v${v} is not handed in; only a handed-in version can be approved`);
  if (entry.approvedVersions.includes(v)) throw new ModelRefused(`v${v} is approved already`);
  return save(entry, before, { ...entry.meta, approvals: [...entry.meta.approvals, { v, at: stamp(), by: 'owner' }] }, w, `approve v${v}`);
}
