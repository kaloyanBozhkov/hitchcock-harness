// Library models: <library>/models/<id>/ with meta.json, source/ and one folder per version, v<N>/ (the .blend, the
// .glb, model.json, notes-v<N>.md, review/). A model is made in rounds, one version each. A version is open until it is
// handed in; from then on it is locked and every change goes into v<N+1>. An approved version is a locked one the
// owner approved, or an assistant of theirs for them while they let it (`model.py approve`; workshop/assistant.ts); it stays approved, unless they take such an assistant's approval back, and films pin it. The rule's one home: studio/tools/blender/README.md, Library
// models. studio/tools/blender/model.py makes a model, gives the folder to write into and hands a version in; the app
// reads models here and records the owner's actions: notes (the next round); approve, a click of the owner's own (no shell
// command makes that one; server/workshop/click.ts keeps the click), and taking an assistant's approval back; discard, a tag that hides the model from the Workshop's
// list and deletes nothing; and, for a discarded model that was never approved, deleting its folder. meta.json is written under meta.json.lock, which model.py takes too
// (Writer.replaceWhole). The default voice (`voice`, those before it in `voices`, their files in voice/) is the owner's
// choice too, and no version's: setVoice writes it, server/workshop/voice.ts says which voices may be one. Status and the approved version are derived, never stored: modelState, the same rule as
// model.py's model_state (one shared fixture, studio/tools/blender/fixtures/model-states.json).
// Not a LibraryKind: models are not in listLibrary or the Library page (the Workshop shows them).
import { createHash } from 'node:crypto';
import { createReadStream, promises as fs } from 'node:fs';
import path from 'node:path';
import type { Despite } from '../../lib/workshop';
import { isDir, isFile, WriteRefused, type Writer } from '../actions/writes';
import { realInside } from './save';
import { readJson } from './sources';
import { LIBRARY_ID, LibraryUnavailable, libraryReachable, libraryRoot } from './store';

export type ModelType = 'character' | 'prop';
export type ModelStatus = 'draft' | 'in review' | 'approved';

export interface ModelRound {
  n: number;
  at: string;                   // UTC, …Z
  by: 'owner' | 'alma';
  asked: string;                // the brief (round 1) or the notes
  start?: 'build' | 'generate' | 'refine';
  v?: number;                   // v, handed and sums: set together by model.py hand-in
  handed?: string;
  sums?: Record<string, string>;      // each file of v<N>/ as handed in: "sha256:<hex>" (model.py check compares)
  no_sheet?: string;            // why v<N> was handed in without a review sheet (model.py hand-in --no-sheet); shown in its place
}

/** An approval: the owner's click, or one their assistant made for them while they let it (server/workshop/assistant.ts),
 *  with its name, what it looked at and why what the checks found may stay. */
export type ModelApproval = { v: number; at: string; by: 'owner' } | { v: number; at: string; by: 'assistant'; name: string; looked: string; despite?: Despite[] };
export interface TakenBack { v: number; at: string; name: string; looked: string; despite?: Despite[]; back: string }

export interface ModelMeta {
  id: string;
  kind: 'model';
  name: string;
  type: ModelType;
  style: string;
  made: string;
  rounds: ModelRound[];
  approvals: ModelApproval[];
  taken_back?: TakenBack[];     // an assistant's approvals the owner took back: that version is theirs alone to approve from then on
  tags?: string[];
  note?: string;
  voice?: ModelVoice;           // the default voice; a film gets it with the model
  voices?: ModelVoice[];        // the default voices before it, the latest last
}

export type VoiceSetting = string | number | boolean | null;
/** A default voice (model.py's VOICE): a voice on fal.ai, with what it takes to speak in it again. Files are paths from
 *  the model's folder, all in voice/. */
export interface ModelVoice {
  voice_id: string;             // "fal:<endpoint>#<voice>", as in a film's voices/cast.json
  voice_type: 'fal';
  model: string;                // the endpoint's label, "ElevenLabs v4"
  /** `voice`: a preset, a clone's id, or "ref:voice/<file>" for a recording Chatterbox copies. `clone_of`: the clip a
   *  clone was made from, since fal deletes a clone 7 days after its last use. */
  fal: { endpoint: string; voice: string; settings: Record<string, VoiceSetting>; clone_of?: string };
  preview: string;              // its recording
  f0?: number | null;           // Hz
  seconds?: number | null;
  source: string;               // "Workshop voice round r1, option 2"
  at: string;                   // UTC, …Z: when it was made the default
  by: 'owner';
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

/** What a film gets when it casts the model: its approved version and its default voice, never stored (model.py's
 *  preset_of). It says what the files say; whether a film may use the version, or the voice, is castReady's word
 *  (server/workshop/ready.ts). */
export interface ModelPreset {
  v: number;
  style: { id: string; version: number | null };
  height: number | null;
  rig: { kind: string; map: string | null } | null;
  face: { mouth: string; blink: string | boolean | null } | null;
  voice: ModelVoice | null;
  castable: boolean;
}

export interface ModelEntry extends ModelState { meta: ModelMeta; dir: string; versions: ModelVersion[] }

/** A refused change, in plain words: #38's routes answer it with its status (409, or 404 for no such model). */
export class ModelRefused extends Error {
  constructor(message: string, readonly status: 404 | 409 = 409) {
    super(message);
  }
}

/** meta.json's tag of a model the owner discarded. */
export const DISCARDED = 'discarded';
export const isDiscarded = (m: Pick<ModelMeta, 'tags'>): boolean => !!m.tags?.includes(DISCARDED);

/** Where a voice round of the model's bench leaves its candidates (tools/voices/hf_candidates.py). */
export const BENCH_VOICES = 'bench/voices/options/';

const VERSION = /^v([1-9]\d*)$/;
const NOTES = 4000;
const STAMP = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z$/;   // model.py's: UTC, …Z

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

/** Counted in characters, as Python counts them, not in the two halves of an emoji. */
const text = (v: unknown, most: number): boolean => typeof v === 'string' && v.length >= 1 && [...v].length <= most;
const between = (v: unknown, most: number): boolean => v === null || (typeof v === 'number' && v >= 0 && v <= most);
const VOICE_FILE = /^voice\/[A-Za-z0-9][A-Za-z0-9._-]*$/;
const voiceFile = (v: unknown): boolean => typeof v === 'string' && VOICE_FILE.test(v);
const ENDPOINT = /^[a-z0-9][a-z0-9._-]*(\/[a-z0-9._-]+)+$/;
type Rule = [want: string, ok: (v: unknown) => boolean, optional?: true];
const VOICE_RULES: Record<keyof ModelVoice, Rule> = {
  voice_id: ['a string of 1 to 400 characters', (v) => text(v, 400)],
  voice_type: ['fal', (v) => v === 'fal'],
  model: ['a string of 1 to 80 characters', (v) => text(v, 80)],
  fal: ['an object with endpoint, voice and settings', (v) => !!v && typeof v === 'object' && !Array.isArray(v)],
  preview: ['a file of the model\'s own voice folder, "voice/<name>"', voiceFile],
  f0: ['a number from 0 to 2000, or null', (v) => between(v, 2000), true],
  seconds: ['a number from 0 to 3600, or null', (v) => between(v, 3600), true],
  source: ['a string of 1 to 400 characters', (v) => text(v, 400)],
  at: ['a UTC time, YYYY-MM-DDTHH:MM:SSZ', (v) => stamped(v)],
  by: ['owner', (v) => v === 'owner'],
  note: ['a string of 1 to 400 characters', (v) => text(v, 400), true],
};
const FAL_RULES: Record<keyof ModelVoice['fal'], Rule> = {
  endpoint: ['a fal endpoint id in lower case, owner/model', (v) => typeof v === 'string' && ENDPOINT.test(v)],
  voice: ['a string of 1 to 200 characters', (v) => text(v, 200)],
  settings: ['an object of plain values', (v) => !!v && typeof v === 'object' && !Array.isArray(v) && Object.values(v).every((x) => x === null || ['string', 'number', 'boolean'].includes(typeof x))],
  clone_of: ['a file of the model\'s own voice folder, "voice/<name>"', voiceFile, true],
};
function ruled(v: Record<string, unknown>, rules: Record<string, Rule>, at: string): string[] {
  const unknown = Object.keys(v).filter((k) => !Object.hasOwn(rules, k)).map((k) => `${at}${k}: not a key of a voice (${Object.keys(rules).join(', ')})`);
  return [...unknown, ...Object.entries(rules).flatMap(([k, [want, ok, optional]]) => (v[k] === undefined ? (optional ? [] : [`${at}${k}: missing`]) : ok(v[k]) ? [] : [`${at}${k}: ${want}`]))];
}
/** Every problem of a voice in meta.json, "<key>: <problem>", by the same rule and the same keys as model.py's _voice. */
export function voiceProblems(v: unknown, at = 'voice'): string[] {
  if (!v || typeof v !== 'object' || Array.isArray(v)) return [`${at}: an object with voice_id, voice_type, model, fal, preview, source, at and by`];
  const x = v as Record<string, unknown>;
  const out = ruled(x, VOICE_RULES, `${at}.`);
  if (!VOICE_RULES.fal[1](x.fal)) return out;
  const fal = x.fal as Record<string, unknown>;
  out.push(...ruled(fal, FAL_RULES, `${at}.fal.`));
  if (typeof fal.voice !== 'string' || !FAL_RULES.voice[1](fal.voice)) return out;
  if (fal.voice.startsWith('ref:') && !voiceFile(fal.voice.slice(4))) out.push(`${at}.fal.voice: a copied voice names the recording it copies, "ref:voice/<name>"`);
  if (FAL_RULES.endpoint[1](fal.endpoint) && VOICE_RULES.voice_id[1](x.voice_id) && x.voice_id !== falId(String(fal.endpoint), fal.voice)) out.push(`${at}.voice_id: not what its fal block says`);
  return out;
}
export const falId = (endpoint: string, voice: string): string => `fal:${endpoint}#${voice}`;

/** The character preset an approved model is, from its approved version's record; null until one is approved. */
export function presetOf(m: Pick<ModelEntry, 'meta' | 'approved' | 'castable' | 'versions'>): ModelPreset | null {
  if (m.approved === null) return null;
  const rec = (m.versions.find((x) => x.v === m.approved)?.record ?? {}) as { style?: { id?: unknown; version?: unknown }; height?: unknown; rig?: Partial<NonNullable<ModelPreset['rig']>> | null; face?: Partial<NonNullable<ModelPreset['face']>> | null };
  return {
    v: m.approved,
    style: { id: typeof rec.style?.id === 'string' ? rec.style.id : m.meta.style, version: typeof rec.style?.version === 'number' ? rec.style.version : null },
    height: typeof rec.height === 'number' ? rec.height : null,
    rig: typeof rec.rig?.kind === 'string' ? { kind: rec.rig.kind, map: rec.rig.map ?? null } : null,
    face: typeof rec.face?.mouth === 'string' ? { mouth: rec.face.mouth, blink: rec.face.blink ?? null } : null,
    voice: m.meta.voice !== undefined && !voiceProblems(m.meta.voice).length ? m.meta.voice : null,
    castable: m.castable,
  };
}

/** The folder of a library id, or undefined. */
const folderOf = (id: string): string | undefined => (LIBRARY_ID.test(id) ? path.join(modelsRoot(), id) : undefined);

/** Enough of a meta.json to read it by (model.py check holds the whole rule): what a reader sorts, counts or shows. */
function isMeta(v: unknown, id: string): v is ModelMeta {
  const m = v as ModelMeta | undefined;
  return !!m && typeof m === 'object' && m.kind === 'model' && m.id === id && typeof m.name === 'string' && typeof m.style === 'string'
    && Array.isArray(m.rounds) && m.rounds.length > 0 && m.rounds.every((r) => !!r && typeof r === 'object' && typeof r.at === 'string' && typeof r.asked === 'string')
    && Array.isArray(m.approvals) && m.approvals.every((a) => !!a && typeof a === 'object' && typeof a.v === 'number' && typeof a.at === 'string')
    && (m.tags === undefined || Array.isArray(m.tags)) && (m.taken_back === undefined || Array.isArray(m.taken_back));
}

const whole = (v: unknown): v is number => Number.isInteger(v) && (v as number) >= 1;
/** A real time: a day the month does not have, or 24:00, reads as another one, and model.py refuses it. */
const stamped = (v: unknown): boolean => typeof v === 'string' && STAMP.test(v) && !Number.isNaN(Date.parse(v)) && new Date(v).toISOString().slice(0, 19) === v.slice(0, 19);

/** A meta.json fit to be written on: whole numbers and UTC times where model.py check wants them (it holds the rest). A
 *  default voice that cannot be read stops nothing, as in model.py's _blocking: setVoice is what puts another in its place. */
function writable(m: ModelMeta): boolean {
  return m.rounds.every((r, i) => r.n === i + 1 && stamped(r.at) && (r.v === undefined || (whole(r.v) && stamped(r.handed))))
    && m.approvals.every((a) => !!a && whole(a.v) && stamped(a.at));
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

/** The models whose meta.json is there and cannot be read (not JSON, or not a model's): their folders' names. */
export async function unreadableModels(): Promise<string[]> {
  const names = (await fs.readdir(modelsRoot()).catch(() => [] as string[])).filter((n) => LIBRARY_ID.test(n)).sort();
  const bad = await Promise.all(names.map(async (n) => (await isFile(path.join(modelsRoot(), n, 'meta.json'))) && !(await load(n))));
  return names.filter((_, i) => bad[i]);
}

/** Every model, the newest round first; a folder without a readable meta.json is skipped (unreadableModels names it). */
export async function listModels(): Promise<ModelEntry[]> {
  const names = (await fs.readdir(modelsRoot()).catch(() => [] as string[])).filter((n) => !n.startsWith('.'));
  const models = (await Promise.all(names.map(getModel))).filter((m): m is ModelEntry => !!m);
  const latest = (m: ModelEntry): string => m.meta.rounds[m.meta.rounds.length - 1].at;
  return models.sort((a, b) => latest(b).localeCompare(latest(a)) || a.meta.id.localeCompare(b.meta.id));
}

/** A file of a model under v<N>/ (any depth), source/ or voice/, or a voice candidate of its bench (bench/voices/options/,
 *  nothing else of the bench), for the Workshop's file route: no "..", no absolute path, and a symlink that leads out of
 *  the model's folder is refused. */
export async function modelFile(id: string, rel: string): Promise<string | undefined> {
  const parts = rel.split(/[\\/]/);
  if (path.isAbsolute(rel) || parts.length < 2 || parts.some((p) => !p || p === '.' || p === '..')) return undefined;
  if (!['source', 'voice'].includes(parts[0]) && !VERSION.test(parts[0]) && !(parts.length === 4 && rel.startsWith(BENCH_VOICES))) return undefined;
  const dir = folderOf(id);
  if (!dir || !(await isFile(path.join(dir, 'meta.json')))) return undefined;
  const file = path.join(dir, ...parts);
  return (await isFile(file)) && (await realInside(file, dir)) ? file : undefined;
}

/** The model to change: refused when there is none (the library's drive being away named as such), or when its
 *  meta.json is not fit to be written on. */
async function toChange(id: string): Promise<{ entry: ModelEntry; text: string }> {
  const found = await load(id);
  if (!found) {
    if (!(await libraryReachable())) throw new LibraryUnavailable();
    throw new ModelRefused(`no such model: ${id}`, 404);
  }
  if (!writable(found.entry.meta)) throw new ModelRefused(`${id}'s meta.json has problems; nothing written (studio/tools/blender/model.py check ${id} names them)`);
  return found;
}

const stamp = (): string => new Date().toISOString().replace(/\.\d{3}Z$/, 'Z');

/** Writes meta.json whole, once it still holds what was read, under the lock model.py takes too (Writer.replaceWhole). */
async function save(entry: ModelEntry, before: string, meta: ModelMeta, w: Writer, note: string): Promise<ModelEntry> {
  try {
    await w.replaceWhole(path.join(entry.dir, 'meta.json'), before, JSON.stringify(meta, null, 1) + '\n', note);
  } catch (e) {
    throw e instanceof WriteRefused ? new ModelRefused(e.message) : e;
  }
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

/** Each file's sum with the state of the file it was read from: a page that looks every few seconds sums a file again only
 *  when its size, times or inode changed (the change time cannot be set back). */
const summed = new Map<string, { of: string; sum: string }>();
export async function sumOf(file: string): Promise<string | undefined> {
  const st = await fs.lstat(file).catch(() => undefined);
  if (!st?.isFile()) return undefined;
  const of = [st.ino, st.size, st.mtimeMs, st.ctimeMs].join();
  const had = summed.get(file);
  if (had?.of === of) return had.sum;
  const h = createHash('sha256');
  for await (const chunk of createReadStream(file)) h.update(chunk as Buffer);
  const sum = `sha256:${h.digest('hex')}`;
  if (summed.size > 5000) summed.clear();
  summed.set(file, { of, sum });
  return sum;
}

/** Every name under a version's folder but the Mac's own (model.py's JUNK), hidden files and links included. */
async function namesUnder(dir: string, rel = ''): Promise<string[]> {
  const out: string[] = [];
  for (const e of await fs.readdir(path.join(dir, rel), { withFileTypes: true }).catch(() => [])) {
    if (/^(\.DS_Store|\._.*)$/.test(e.name)) continue;
    const name = rel ? `${rel}/${e.name}` : e.name;
    if (e.isDirectory()) out.push(...(await namesUnder(dir, name)));
    else out.push(name);
  }
  return out;
}

/** One sum over the sums a version was handed in with: what a press of Approve says yes to (workshop/click.ts). Undefined
 *  without them. */
export function handedInAs(m: Pick<ModelEntry, 'meta'>, v: number): string | undefined {
  const sums = m.meta.rounds.find((r) => r.v === v)?.sums;
  if (!sums || !Object.keys(sums).length) return undefined;
  return `sha256:${createHash('sha256').update(JSON.stringify(Object.entries(sums).sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0)))).digest('hex')}`;
}

/** Why a handed-in version is not what was handed in, as model.py check finds it (a file changed, missing, added, or now a
 *  link; its folder gone; no sums to tell by); undefined when it is. What the owner approves, and what a film gets, is
 *  what was handed in. */
export async function notAsHandedIn(m: Pick<ModelEntry, 'dir' | 'meta'>, v: number): Promise<string | undefined> {
  const sums = m.meta.rounds.find((r) => r.v === v)?.sums;
  if (!sums || !Object.keys(sums).length) return 'it was handed in without the sums of its files, so nothing shows that they are the same';
  const dir = path.join(m.dir, `v${v}`);
  if (!(await isDir(dir))) return 'its folder is gone';
  const out: string[] = [];
  for (const [name, was] of Object.entries(sums)) if ((await sumOf(path.join(dir, name))) !== was) out.push(name);
  out.push(...(await namesUnder(dir)).filter((f) => !(f in sums)));
  return out.length ? `changed since it was handed in: ${out.slice(0, 3).join(', ')}${out.length > 3 ? ` and ${out.length - 3} more` : ''}` : undefined;
}

/** The owner's approval of a handed-in version, any of them (an older one too, or one approved before); the latest
 *  approval made is the model's approved version. Only ever the owner's own click. One an assistant approved for them
 *  becomes theirs in its place. */
export async function approveModel(id: string, v: number, w: Writer): Promise<ModelEntry> {
  const { entry, text: before } = await toChange(id);
  if (!Number.isInteger(v) || v < 1 || v > entry.lockedThrough) throw new ModelRefused(`v${v} is not handed in; only a handed-in version can be approved`);
  const theirs = entry.approved === v && entry.meta.approvals.at(-1)?.by === 'assistant';
  if (entry.approved === v && !theirs) throw new ModelRefused(`v${v} is the approved version already`);
  if (isDiscarded(entry.meta)) throw new ModelRefused(`${id} is discarded; bring it back first`);
  const why = await notAsHandedIn(entry, v);
  if (why) throw new ModelRefused(`v${v} was not approved: ${why}. Ask for a new version instead`);
  return save(entry, before, { ...entry.meta, approvals: [...(theirs ? entry.meta.approvals.slice(0, -1) : entry.meta.approvals), { v, at: stamp(), by: 'owner' }] }, w, `approve v${v}`);
}

/** The approval an assistant made of the approved version, for the owner; undefined for one of their own. */
export function madeForYou(m: Pick<ModelMeta, 'approvals'>): Extract<ModelApproval, { by: 'assistant' }> | undefined {
  const a = m.approvals.at(-1);
  if (a?.by !== 'assistant') return undefined;
  // (one written by hand may lack them)
  const { despite, ...rest } = a;
  const kept = Array.isArray(despite) ? despite.filter((d) => (d?.result === 'warn' || d?.result === 'fail') && typeof d.said === 'string' && typeof d.reason === 'string').map(({ result, said, reason }) => ({ result, said, reason })) : [];
  return { ...rest, name: typeof a.name === 'string' && a.name.trim() ? a.name : 'your assistant', looked: typeof a.looked === 'string' ? a.looked : '', ...(kept.length ? { despite: kept } : {}) };
}

/** Takes an assistant's approval of the approved version back: the version waits for the owner again, and the one approved
 *  before it is what films get. It is kept apart, so that no assistant approves that version a second time. Only ever the
 *  owner's own click. */
export async function takeBack(id: string, v: number, w: Writer): Promise<ModelEntry> {
  const { entry, text: before } = await toChange(id);
  const a = madeForYou(entry.meta);
  if (!a || a.v !== v) throw new ModelRefused(`v${v} is not a version your assistant approved for you, or not the approved one any more: look again`);
  return save(entry, before, { ...entry.meta, approvals: entry.meta.approvals.slice(0, -1), taken_back: [...(entry.meta.taken_back ?? []), { v, at: a.at, name: a.name, looked: a.looked, ...(a.despite ? { despite: a.despite } : {}), back: stamp() }] }, w, `take back the approval of v${v}`);
}

/** Whether `rel` is a file of `dir`'s own, with no link on the way to it (`dir` itself may be one). */
export async function ownFile(dir: string, rel: string): Promise<boolean> {
  const [at, real] = await Promise.all([path.join(dir, rel), dir].map((p) => fs.realpath(p).catch(() => undefined)));
  return !!at && !!real && at === path.join(real, rel) && at.startsWith(real + path.sep) && (await isFile(at));
}

/** A recording to copy into voice/: where it is, and its sum as the owner heard it. */
export interface VoiceFile { file: string; sum: string }
/** A voice to become the default: what meta.json keeps of it, and its recordings, not in voice/ yet. `copied`: the one a
 *  Chatterbox voice copies; `cloned`: the clip a clone was made from. */
export interface NewVoice extends Pick<ModelVoice, 'model' | 'f0' | 'seconds' | 'source'> {
  endpoint: string;
  voice?: string;               // left out for `copied`
  settings: Record<string, VoiceSetting>;
  preview: VoiceFile;
  copied?: VoiceFile;
  cloned?: VoiceFile;
}

/** A voice that cannot be read as it can be kept: without the keys nobody knows and the optional ones that are wrong, its
 *  id as its fal block says; undefined when what it needs is missing or wrong. */
function mendedVoice(v: unknown): ModelVoice | undefined {
  if (!voiceProblems(v).length) return v as ModelVoice;
  const block = (x: unknown): Record<string, unknown> => (x && typeof x === 'object' && !Array.isArray(x) ? (x as Record<string, unknown>) : {});
  const known = (x: Record<string, unknown>, rules: Record<string, Rule>) => Object.fromEntries(Object.entries(x).filter(([k, y]) => Object.hasOwn(rules, k) && !(rules[k][2] && !rules[k][1](y))));
  const fal = known(block(block(v).fal), FAL_RULES);
  const mended = { ...known(block(v), VOICE_RULES), fal, voice_id: falId(String(fal.endpoint), String(fal.voice)) };
  return voiceProblems(mended).length ? undefined : (mended as unknown as ModelVoice);
}

/** Makes a voice the model's default: a new one, its recordings copied into voice/ under new names (<id>-voice-<k>…,
 *  nothing overwritten, no link followed, each one what the owner heard), or one of the voices before, by its recording (`earlier`, its `preview`).
 *  The voice it replaces goes to the end of `voices`; one that cannot be read, there or before, is mended for it, or, when
 *  it cannot be, written into the writes log as it was. No version is touched. Only ever the owner's own click. */
export async function setVoice(id: string, next: NewVoice | { earlier: string }, w: Writer): Promise<ModelEntry> {
  const { entry, text: before } = await toChange(id);
  const { voice: old, voices: earlier, ...rest } = entry.meta;
  if (rest.type !== 'character') throw new ModelRefused('a prop has no voice');
  if (isDiscarded(rest)) throw new ModelRefused(`${id} is discarded; bring it back first`);
  const all: unknown[] = [...(Array.isArray(earlier) ? earlier : earlier === undefined ? [] : [earlier]), ...(old === undefined ? [] : [old])];
  const lost = all.filter((v) => !mendedVoice(v));
  const was = old === undefined ? undefined : mendedVoice(old);
  const voices = (Array.isArray(earlier) ? earlier : []).flatMap((v) => mendedVoice(v) ?? []);
  const write = async (voice: ModelVoice, kept: ModelVoice[]): Promise<ModelEntry> => {
    const now = await save(entry, before, { ...rest, voice, ...(kept.length || was ? { voices: [...kept, ...(was ? [was] : [])] } : {}) }, w, `default voice: ${voice.voice_id}`);
    for (const v of lost) await w.wrote(w.show(path.join(entry.dir, 'meta.json')), `an earlier voice that could not be read, taken out: ${JSON.stringify(v).slice(0, 2000)}`);
    return now;
  };
  if ('earlier' in next) {
    const back = voices.find((v) => v.preview === next.earlier);
    if (!back) throw new ModelRefused('there is no such earlier voice');
    return write({ ...back, at: stamp(), by: 'owner' }, voices.filter((v) => v !== back));
  }
  const dir = path.join(entry.dir, 'voice');
  await w.mkdir(dir);
  if (!(await fs.lstat(dir)).isDirectory()) throw new ModelRefused(`${id}'s voice folder is a link, or no folder; nothing written`);
  const stem = `${id}-voice-`;
  // after every number in the folder and in meta.json: the name of a recording that is gone is never given to another
  const named = [...(await fs.readdir(dir)), ...[...JSON.stringify(all).matchAll(/voice\/([A-Za-z0-9._-]+)/g)].map((x) => x[1])];
  const k = 1 + Math.max(0, ...named.map((n) => (n.startsWith(stem) ? Number.parseInt(n.slice(stem.length), 10) || 0 : 0)));
  const made: string[] = [];
  const take = async (from: VoiceFile, what: string): Promise<string> => {
    const name = `${stem}${k}${what}${path.extname(from.file).toLowerCase()}`;
    await w.copyNew(from.file, path.join(dir, name), `default voice of ${id}`).catch((e: NodeJS.ErrnoException) => {
      throw e.code === 'EEXIST' ? new ModelRefused(`${id}'s voice was being chosen at the same time; nothing written, look again`) : e;
    });
    made.push(name);
    if ((await sumOf(path.join(dir, name))) !== from.sum) throw new ModelRefused('the recording changed while it was copied; nothing written, look again');
    return `voice/${name}`;
  };
  try {
    const preview = await take(next.preview, '');
    const voice = next.copied ? `ref:${await take(next.copied, '-copied')}` : next.voice ?? '';
    const clone = next.cloned && (await take(next.cloned, '-cloned'));
    const voiceNow: ModelVoice = {
      voice_id: falId(next.endpoint, voice), voice_type: 'fal', model: next.model, fal: { endpoint: next.endpoint, voice, settings: next.settings, ...(clone ? { clone_of: clone } : {}) },
      preview, f0: next.f0 ?? null, seconds: next.seconds ?? null, source: next.source, at: stamp(), by: 'owner',
    };
    const wrong = voiceProblems(voiceNow);
    if (wrong.length) throw new ModelRefused(`this voice cannot be written down (${wrong[0]})`);
    return await write(voiceNow, voices);
  } catch (e) {
    // the copies this press made go again, unless meta.json names them already (written, and its line in the log was not)
    const kept = await fs.readFile(path.join(entry.dir, 'meta.json'), 'utf8').catch(() => '');
    for (const name of made.filter((n) => !kept.includes(`voice/${n}`))) await fs.rm(path.join(dir, name), { force: true });
    throw e;
  }
}

/** Hides the model from the Workshop's list (`on`), or brings it back: a tag in meta.json, nothing deleted. */
export async function discardModel(id: string, on: boolean, w: Writer): Promise<ModelEntry> {
  const { entry, text: before } = await toChange(id);
  if (isDiscarded(entry.meta) === on) return entry;
  const tags = (entry.meta.tags ?? []).filter((t) => t !== DISCARDED);
  return save(entry, before, { ...entry.meta, tags: on ? [...tags, DISCARDED] : tags }, w, on ? 'discard' : 'bring back');
}

/** Whether the model's files may be deleted: only one the owner discarded, and only one that was never approved, since a
 *  film may have pinned an approved version, one taken back since too. */
export const deletable = (m: Pick<ModelMeta, 'tags' | 'approvals' | 'taken_back'>): boolean => isDiscarded(m) && m.approvals.length === 0 && !m.taken_back?.length;

/** Deletes a discarded, never approved model's folder, for good. It is first moved out of the way under a hidden name, so
 *  no other writer finds it, and read again there: an approval made meanwhile puts it back. */
export async function deleteModel(id: string, w: Writer): Promise<void> {
  const { entry } = await toChange(id);
  const refuse = (m: ModelMeta): void => {
    if (!isDiscarded(m)) throw new ModelRefused(`${id} is not discarded; only a discarded model can be deleted`);
    if (!deletable(m)) throw new ModelRefused(`${id} has an approved version, which a film may use; it stays, hidden`);
  };
  refuse(entry.meta);
  if (!(await fs.lstat(entry.dir)).isDirectory()) throw new ModelRefused(`${id} is a link, not a folder; nothing deleted`);
  const gone = path.join(path.dirname(entry.dir), `.deleted-${id}-${Date.now()}`);
  await fs.rename(entry.dir, gone);
  try {
    refuse(JSON.parse(await fs.readFile(path.join(gone, 'meta.json'), 'utf8')) as ModelMeta);
  } catch (e) {
    await fs.rename(gone, entry.dir);
    throw e;
  }
  await fs.rm(gone, { recursive: true, force: true });
  await w.wrote(w.show(entry.dir), 'deleted for good');
}
