// What the Workshop shows (GET /api/workshop and /api/workshop/<id>): the library's models (library/models.ts) with each
// handed-in version's review sheet (review/index.json and stats.json, written by studio/tools/blender/review_sheet.py;
// its README section says the shapes), its notes and what was asked. Read-only. A sheet is another program's file: every
// field is read for what it is, a word nobody knows is "unknown" and never a pass, and a sheet newer than this reader is
// said to be so. Nothing here needs a film.
import { existsSync, promises as fs } from 'node:fs';
import path from 'node:path';
import { deletable, getModel, handedInAs, isDiscarded, listModels, madeForYou, modelFile, modelsRoot, notAsHandedIn, presetOf, unreadableModels, type ModelEntry, type ModelPreset, type ModelRound, type ModelStatus, type ModelType, type ModelVersion } from '../library/models';
import { libraryReachable, libraryRoot } from '../library/store';
import { readJson } from '../library/sources';
import { readUniverses } from '../library/universes';
import { boxHere, boxVoices, type BoxVoice } from '../record/voices';
import { contentTypeOf, limited, MediaError, type Resolved } from '../media';
import { STUDIO_MISSING, studioDir } from '../config';
import { blenderHere } from '../blenderSettings';
import { HARNESS_ROOT } from '../recipes';
import { falSettings, type FalSettings } from '../fal';
import { assistantNow } from './assistant';
import { clicks, voiceClicks, type ApprovalLine } from './click';
import { modelJobs, type ModelJobs } from './jobs';
import { readyOf, type Ready } from './ready';
import { capped } from './rounds';
import { voiceView, type WorkshopVoice } from './voice';
import { runInPlace } from '../films/optional';
import { universesWith, type BrokenUniverse, type Universe } from '../../lib/universe';
import { gateResult, HEIGHT_MAX, HEIGHT_MIN, type Assistant, type ForYou, type Gate, type Heights, type Measure, type Start } from '../../lib/workshop';

export interface SheetFile { file: string; kind: 'image' | 'video'; label: string; w?: number; h?: number; poster?: string }
export interface SheetItem { key: string; title: string; files: SheetFile[]; missing?: string }
/** The version in numbers (stats.json), the parts the page shows. */
export interface VersionStats {
  height?: number;
  triangles?: number;
  /** Triangles as imported, which the style's budget is held to: a rig of stiff parts adds faces after it. */
  imported?: number;
  budget?: number;
  materials?: number;
  /** `on`: what it was built on, when it was built on another model: that one's kind, or "grumpy-baker v2". */
  madeFrom?: { kind: string; service?: string; cost?: string; on?: { kind: string; model?: string } };
  cost?: { eur: number; cap: number };
}
export interface WorkshopVersion {
  v: number;
  round: number;
  asked: string;
  by: 'owner' | 'alma';
  askedAt: string;
  handed: string;
  /** Approved at any time; `current` is the one films get. */
  approved: boolean;
  current: boolean;
  /** The approved one, when an assistant approved it for the owner. */
  forYou?: ForYou;
  /** The approved one, with the owner's last press not behind it (ready.ts). */
  noClick?: boolean;
  /** Why it is not what was handed in: "changed since it was handed in: model.json". */
  changed?: string;
  /** One sum over the files it was handed in with: a press of Approve sends back the one the page showed. */
  files?: string;
  /** The Modeler's notes-v<n>.md. */
  notes?: string;
  /** Why it was handed in without a review sheet: shown in its place, and with a sheet that is of other files. */
  noSheet?: string;
  items?: SheetItem[];
  /** Why its sheet cannot be shown, when there is one. */
  sheetProblem?: string;
  gates?: Gate[];
  /** The checks are the model's own record, not the sheet's: there is no sheet of these files. */
  gatesFromRecord?: boolean;
  stats?: VersionStats;
  rig: ModelPreset['rig'];
  face: ModelPreset['face'];
}
export interface WorkshopRow {
  id: string;
  name: string;
  type: ModelType;
  style: string;
  status: ModelStatus;
  /** Rounds so far, the open one included. */
  rounds: number;
  /** The newest round's time. */
  at: string;
  asked: string;
  /** The newest version handed in, its front picture and its checks. */
  v?: number;
  picture?: string;
  gates?: Pick<Gate, 'title' | 'result'>[];
  approved: number | null;
  /** The assistant that approved it for the owner; absent when they did. */
  forYou?: string;
  /** Why the approved version cannot go into a film (ready.ts). */
  notReady?: string;
  /** The newest version was handed in after the last approval, or nothing is approved: it is the owner's turn. */
  waits: boolean;
  /** The prices that wait for the owner's yes: how many, and what they come to, €. */
  paid?: { n: number; eur: number };
}
/** What a generated start costs a try, from words and from a picture, by the endpoints that are on; `why` it cannot be
 *  made here. The real price is on the quote card of each try. */
export interface GenerateStart { text?: { eur: number; service: string }; image?: { eur: number; service: string }; checked?: string; why?: string }
/** A style of the New model form, with the heights its hand-made characters pass at, and those that start from a generated
 *  model or a file, when they are known. */
export interface ModelStyle { id: string; name: string; version?: number; heights?: Heights; received?: Heights }
export interface WorkshopList {
  root: string;
  models: WorkshopRow[];
  discarded: WorkshopRow[];
  /** Models whose files cannot be read, by their folders' names. */
  unreadable: string[];
  /** The owner's universes, by their ids, and those whose file cannot be read. */
  universes: Universe[];
  brokenUniverses: BrokenUniverse[];
  /** The voices of the voice box, and why none can be made now, as on the record page (../record/voices.ts). */
  voices: BoxVoice[];
  boxless?: 'none' | 'broken';
  styles: ModelStyle[];
  generate: GenerateStart;
  /** The switch "Let my assistant approve for me". */
  assistant: Assistant;
  /** Why no model can be made or changed now, in plain words; absent when one can. */
  blocked?: string;
  note?: string;
}
export interface WorkshopView {
  id: string;
  dir: string;
  name: string;
  type: ModelType;
  style: string;
  /** The style's name ("Cute"). */
  styleName: string;
  status: ModelStatus;
  rounds: number;
  /** Rounds are at the cap: the next one needs the owner's yes (rounds.ts). */
  capped: boolean;
  /** As on the list: the newest version is the owner's to decide on. */
  waits: boolean;
  /** The Modeler's job on this model, by the names it may have in the thread. */
  modelers: string[];
  /** Handed-in versions, the newest first. */
  versions: WorkshopVersion[];
  /** The round being made: its version, what was asked and since when. */
  open?: { v: number; round: number; asked: string; by: 'owner' | 'alma'; at: string };
  /** What its first round started from. */
  start: Start;
  /** Its paid jobs, those that wait for the owner's yes and those that were answered, and what it has spent (jobs.ts). */
  jobs: ModelJobs;
  /** What a film gets, and whether it may (ready.ts). */
  preset?: ModelPreset & Ready;
  /** Its default voice and what can be chosen instead (voice.ts); a prop has none. */
  voice?: WorkshopVoice;
  /** The names of the universes it is in. */
  universes: string[];
  discarded: boolean;
  deletable: boolean;
  blocked?: string;
  /** The reference pictures and files it was started with, in source/. */
  source: string[];
}

/** The Modeler's recipe (#36). Until it is there, or without Blender, no model can be made: the page says so. */
export const MODEL_RECIPE = path.join(HARNESS_ROOT, 'recipes', 'model.md');
export function blockedWhy(recipe: string = MODEL_RECIPE): string | undefined {
  if (!existsSync(/*turbopackIgnore: true*/ recipe)) return 'The Modeler, the helper that builds models in Blender, is not in this version of the app yet. The models that are here can be looked at and approved.';
  if (!blenderHere()) return 'Blender was not found on this computer, and models are built in it. Settings, Services says how to set it up.';
  return undefined;
}

/** The Workshop is in the menu of a computer with Blender on it, or with a model in its library. The films list asks, so
 *  a library that does not answer is given up after a second, and not tried again until it does (films/optional.ts). */
export async function workshopShown(): Promise<boolean> {
  return blenderHere() || !!(await runInPlace(modelsRoot(), '/bin/ls', ['-1', modelsRoot()])).out?.trim();
}

// ---- A version's review sheet

const SCHEMA = 1;
type Loose = Record<string, unknown>;
const obj = (v: unknown): Loose => (v && typeof v === 'object' && !Array.isArray(v) ? (v as Loose) : {});
const list = (v: unknown): Loose[] => (Array.isArray(v) ? v.map(obj) : []);
const str = (v: unknown): string | undefined => (typeof v === 'string' && v.trim() ? v : undefined);
const num = (v: unknown): number | undefined => (typeof v === 'number' && Number.isFinite(v) ? v : undefined);
const plainName = (v: unknown): string | undefined => { const s = str(v); return s && !/[/\\\0]/.test(s) && !s.startsWith('.') ? s : undefined; };

/** The items of an index, in its order. A file it names that is not there counts as missing, and says so. */
function itemsOf(index: Loose, files: string[]): SheetItem[] {
  return list(index.items).flatMap((x): SheetItem[] => {
    const key = str(x.key);
    if (!key) return [];
    const named = list(x.files).flatMap((f): SheetFile[] => {
      const file = plainName(f.file);
      if (!file) return [];
      return [{ file, kind: f.kind === 'video' ? 'video' : 'image', label: str(f.label) ?? file, w: num(f.w), h: num(f.h), poster: plainName(f.poster) }];
    });
    const there = named.filter((f) => files.includes(`review/${f.file}`));
    const gone = named.filter((f) => !there.includes(f)).map((f) => f.file);
    // sheets made before #38 name issues in their words, which say nothing to the owner
    const missing = [str(x.missing)?.replace(/\s*\((?:#\d+(?:,\s*)?)+\)/g, ''), gone.length ? `not in the folder: ${gone.join(', ')}` : ''].filter(Boolean).join('; ') || (there.length ? undefined : 'nothing here, and the sheet does not say why');
    return [{ key, title: str(x.title) ?? key, files: there, ...(missing ? { missing } : {}) }];
  });
}

const TITLES: Record<string, string> = { import: 'Import', rig: 'Rig', face: 'Face', scene: 'Figure check' };
const measureOf = (m: Loose): Measure => ({
  name: str(m.name) ?? '?', value: num(m.value) ?? str(m.value) ?? null, limit: str(m.limit) ?? null,
  state: m.state === 'ok' || m.state === 'fail' || m.state === 'warn' ? m.state : 'reported', ...(str(m.note) ? { note: str(m.note) } : {}),
});

/** The checks: stats.json's, with their numbers; the index's word wins when the two differ and is the worse one. */
function gatesOf(index: Loose, stats: Loose): Gate[] | undefined {
  const words = obj(index.gates);
  const full = list(stats.gates).flatMap((g): Gate[] => (str(g.key) ? [{
    key: str(g.key)!, title: str(g.title) ?? TITLES[str(g.key)!] ?? str(g.key)!, result: gateResult(g.result),
    failed: Array.isArray(g.failed) ? g.failed.filter((x): x is string => typeof x === 'string') : [], measures: list(g.measures).map(measureOf),
  }] : []));
  const RANK = ['n/a', 'pass', 'not_run', 'unknown', 'warn', 'fail'];
  const out = full.map((g) => { const said = g.key in words ? gateResult(words[g.key]) : g.result; return RANK.indexOf(said) > RANK.indexOf(g.result) ? { ...g, result: said } : g; });
  for (const [key, r] of Object.entries(words)) if (!out.some((g) => g.key === key)) out.push({ key, title: TITLES[key] ?? key, result: gateResult(r), failed: [], measures: [] });
  return out.length ? out : undefined;
}

/** A version with no sheet of its own files: what its record says of the checks, a blank as not run. The record does not
 *  say how the figure check went, but for an own rig, whose weights are its clip check's word (review_sheet.py gates). */
function gatesOfRecord(record: Loose): Gate[] {
  const c = obj(record.checks);
  const own = obj(record.rig).kind === 'own';
  const said: [string, string, unknown][] = [
    ['import', TITLES.import, c.proportions ?? 'not_run'], ['rig', TITLES.rig, own ? 'n/a' : c.weights ?? 'not_run'], ['face', TITLES.face, c.mouth ?? 'not_run'],
    ['scene', own ? 'Clip check' : TITLES.scene, own ? c.weights ?? 'not_run' : record.kind === 'prop' ? 'n/a' : undefined],
  ];
  return said.map(([key, title, r]) => ({ key, title, result: gateResult(r), failed: [], measures: [] }));
}

function statsOf(s: Loose): VersionStats {
  const polys = obj(s.polys);
  const from = obj(s.provenance);
  const base = obj(from.base);
  const under = str(obj(base.provenance).kind);
  const model = /^library:(.+)@(v\d+)$/.exec(str(base.ref) ?? '');
  const paid = obj(from.cost);
  const cost = obj(s.cost);
  const eur = num(cost.eur);
  const cap = num(cost.cap_eur);
  const kind = str(from.kind);
  return {
    height: num(s.height), triangles: num(polys.triangles), imported: num(polys.imported), budget: num(polys.budget), materials: Array.isArray(s.materials) ? s.materials.length : undefined,
    ...(kind ? { madeFrom: { kind, service: str(from.service), ...(num(paid.amount) !== undefined ? { cost: `${num(paid.amount)!.toFixed(2)} ${str(paid.currency) ?? ''}`.trim() } : {}), ...(under ? { on: { kind: under, ...(model ? { model: `${model[1]} ${model[2]}` } : {}) } } : {}) } } : {}),
    ...(eur !== undefined && cap !== undefined ? { cost: { eur, cap } } : {}),
  };
}

interface Sheet { items?: SheetItem[]; problem?: string; gates?: Gate[]; stats?: VersionStats }
async function sheetOf(dir: string, x: ModelVersion): Promise<Sheet> {
  if (!x.files.includes('review/index.json')) return {};
  const index = await readJson(path.join(dir, `v${x.v}`, 'review', 'index.json'));
  if (!index) return { problem: 'its review sheet cannot be read (review/index.json)' };
  if ((num(index.schema) ?? 1) > SCHEMA) return { problem: 'its review sheet was made by a newer version of the tools than this page reads' };
  const stats = obj(await readJson(path.join(dir, `v${x.v}`, 'review', 'stats.json')));
  return { items: itemsOf(index, x.files), gates: gatesOf(index, stats), stats: statsOf(stats) };
}

const NOTES_MAX = 20_000;
async function versionOf(m: ModelEntry, x: ModelVersion, r: ModelRound, noClick = false, changed?: string): Promise<WorkshopVersion> {
  const sheet = await sheetOf(m.dir, x);
  const notes = (await fs.readFile(path.join(m.dir, `v${x.v}`, `notes-v${x.v}.md`), 'utf8').catch(() => '')).trim().slice(0, NOTES_MAX);
  const record = obj(x.record);
  // a sheet that is of other files (no_sheet with a sheet all the same) says nothing about this version's checks
  const own = !r.no_sheet && sheet.gates;
  const rig = obj(record.rig);
  const face = obj(record.face);
  const files = handedInAs(m, x.v);
  const a = m.approved === x.v ? madeForYou(m.meta) : undefined;
  return {
    v: x.v, round: r.n, asked: r.asked, by: r.by, askedAt: r.at, handed: r.handed ?? '', approved: x.approved, current: m.approved === x.v,
    ...(files ? { files } : {}), ...(a ? { forYou: { name: a.name, looked: a.looked, at: a.at, ...(a.despite ? { despite: a.despite } : {}) } } : {}), ...(noClick ? { noClick: true } : {}), ...(changed ? { changed } : {}),
    ...(notes ? { notes } : {}), ...(r.no_sheet ? { noSheet: r.no_sheet } : {}),
    ...(sheet.items ? { items: sheet.items } : {}), ...(sheet.problem ? { sheetProblem: sheet.problem } : {}),
    gates: own || gatesOfRecord(record), ...(own ? {} : { gatesFromRecord: true }),
    ...(sheet.stats && !r.no_sheet ? { stats: sheet.stats } : { stats: { height: num(record.height) } }),
    rig: str(rig.kind) ? { kind: str(rig.kind)!, map: str(rig.map) ?? null } : null,
    face: str(face.mouth) ? { mouth: str(face.mouth)!, blink: (face.blink ?? null) as string | boolean | null } : null,
  };
}

// ---- The two reads

/** Whether the newest version is the owner's to decide on: handed in, and nothing approved since. Approving an older one
 *  with a newer one there is a decision on both. */
function waitsFor(m: ModelEntry): boolean {
  const handed = m.meta.rounds[m.meta.rounds.length - 1].handed;
  const approved = m.meta.approvals.at(-1)?.at;
  return m.status === 'in review' && !(approved && handed && approved >= handed);
}

/** What the Modeler's job on a model is called: its name and its library id, since two models may have one name. */
export const jobOf = (m: ModelEntry): string => `modeler · ${m.meta.name} · ${m.meta.id}`;
/** …and by the name alone, as the recipe has it, while no other model has that name. */
async function jobsOf(m: ModelEntry): Promise<string[]> {
  const name = m.meta.name.toLowerCase();
  const twin = (await listModels()).some((x) => x.meta.id !== m.meta.id && x.meta.name.toLowerCase() === name);
  return [jobOf(m), ...(twin ? [] : [`modeler · ${m.meta.name}`])];
}

async function rowOf(m: ModelEntry, pressed: ApprovalLine[]): Promise<WorkshopRow> {
  const ready = m.approved === null ? undefined : await readyOf(m, pressed);
  const last = m.meta.rounds[m.meta.rounds.length - 1];
  const newest = m.versions.filter((x) => x.locked).at(-1);
  const round = newest && m.meta.rounds.find((r) => r.v === newest.v);
  const v = newest && round ? await versionOf(m, newest, round) : undefined;
  const pictures = v?.items?.flatMap((i) => i.files).filter((f) => f.kind === 'image') ?? [];
  const prices = isDiscarded(m.meta) ? [] : (await modelJobs(m)).prices;
  const picture = (pictures.find((f) => f.label === 'front') ?? pictures[0])?.file;
  return {
    id: m.meta.id, name: m.meta.name, type: m.meta.type, style: m.meta.style, status: m.status, rounds: m.meta.rounds.length, at: last.handed ?? last.at,
    asked: m.meta.rounds[0].asked, approved: m.approved, waits: waitsFor(m), ...(madeForYou(m.meta) ? { forYou: madeForYou(m.meta)!.name } : {}), ...(ready?.why ? { notReady: ready.why } : {}),
    ...(v ? { v: v.v, gates: v.gates?.map(({ title, result }) => ({ title, result })) } : {}),
    ...(v && picture ? { picture: `v${v.v}/review/${picture}` } : {}),
    ...(prices.length ? { paid: { n: prices.length, eur: prices.reduce((n, j) => n + j.eur, 0) } } : {}),
  };
}

/** A handed-in version's picture from the front, as its review sheet has it, else its turntable: a path in the model. */
export async function frontPicture(m: ModelEntry, v: number): Promise<string | undefined> {
  const x = m.versions.find((y) => y.v === v);
  if (!x) return undefined;
  const pictures = (await sheetOf(m.dir, x)).items?.flatMap((i) => i.files).filter((f) => f.kind === 'image') ?? [];
  const front = (pictures.find((f) => f.label === 'front') ?? pictures[0])?.file;
  return front ? `v${v}/review/${front}` : x.files.includes('turntable.png') ? `v${v}/turntable.png` : undefined;
}

/** The heights a character passes its checks at, for a style's build: measured by the Modeler's tools and kept in the studio
 *  (tools/blender/build_heights.json, whose reader is build_guide.py): `boxes` for a style rigged in stiff parts, `rounded`
 *  for any other, built by hand; and under `received` the same for one that starts from a generated model or a file.
 *  Undefined when the file is not there or does not read. */
async function heightsFor(file: string): Promise<(style: Loose, received?: boolean) => Heights | undefined> {
  const all = obj(await readJson(file));
  return (style, received) => {
    const x = obj((received ? obj(all.received) : all)[obj(style.rig).default === 'rigid_parts' ? 'boxes' : 'rounded']);
    const [start, least, most] = [num(x.default), num(x.least), num(x.most)];
    return start !== undefined && least !== undefined && most !== undefined && least >= HEIGHT_MIN && least <= start && start <= most && most <= HEIGHT_MAX ? { start, least, most } : undefined;
  };
}

/** The styles a model can be made in: the shipped ones and the library's own, a library one over a shipped one by id. */
export async function modelStyles(heights: string = path.join(studioDir(), 'tools', 'blender', 'build_heights.json')): Promise<ModelStyle[]> {
  const found = new Map<string, ModelStyle>();
  const at = await heightsFor(heights);
  for (const root of [path.join(studioDir(), 'styles'), path.join(libraryRoot(), 'styles')]) {
    for (const id of (await fs.readdir(/*turbopackIgnore: true*/ root).catch(() => [] as string[])).sort()) {
      const s = await readJson(path.join(root, id, 'style.json'));
      if (!s || s.id !== id) continue;
      const [h, r] = [at(s), at(s, true)];
      found.set(id, { id, name: str(s.name) ?? id, ...(num(s.version) ? { version: num(s.version) } : {}), ...(h ? { heights: h } : {}), ...(r ? { received: r } : {}) });
    }
  }
  return [...found.values()];
}

/** What a generated start would cost, by the fal settings as they are now (the tools' own: ../fal.ts). */
export function generateStart(f: FalSettings = falSettings()): GenerateStart {
  const of = (kind: string) => {
    const e = f.endpoints.find((x) => x.kind === kind && x.isDefault);
    return e?.usd === undefined ? undefined : { eur: e.usd * f.eurPerUsd, service: e.label, checked: e.checked };
  };
  const [text, image] = [of('3d-text'), of('3d-image')];
  const checked = [text?.checked, image?.checked].filter(Boolean).sort()[0];
  const why = !f.keySet ? 'It needs a key of fal.ai, the service that makes them. Settings, Services says how to add one.' : !text && !image ? 'No service that makes models is switched on. Settings, Services lists them.' : undefined;
  return { ...(text ? { text: { eur: text.eur, service: text.service } } : {}), ...(image ? { image: { eur: image.eur, service: image.service } } : {}), ...(checked ? { checked } : {}), ...(why ? { why } : {}) };
}

export async function workshopList(): Promise<WorkshopList> {
  const root = modelsRoot();
  const [models, bad, { universes, broken }, styles, up, pressed, assistant, voices, box] = await Promise.all([listModels(), unreadableModels(), readUniverses(), modelStyles(), libraryReachable(), clicks(), assistantNow(), boxVoices(), boxHere()]);
  // one model that cannot be read never takes the others with it
  const read = await Promise.all(models.map(async (m) => ({ id: m.meta.id, off: isDiscarded(m.meta), row: await rowOf(m, pressed).catch(() => undefined) })));
  const rows = read.flatMap(({ row, off }) => (row ? [{ row, off }] : []));
  const unreadable = [...bad, ...read.filter((r) => !r.row).map((r) => r.id)];
  const blocked = up ? blockedWhy() : STUDIO_MISSING;
  return { root, models: rows.filter((r) => !r.off).map((r) => r.row), discarded: rows.filter((r) => r.off).map((r) => r.row), unreadable, universes, brokenUniverses: broken, voices, ...(box !== 'here' ? { boxless: box } : {}), styles, generate: generateStart(), assistant, ...(blocked ? { blocked } : {}), ...(up ? {} : { note: STUDIO_MISSING }) };
}

export async function viewOf(m: ModelEntry): Promise<WorkshopView> {
  const handed = m.versions.flatMap((x) => { const r = m.meta.rounds.find((y) => y.v === x.v); return r ? [{ x, r }] : []; });
  const last = m.meta.rounds[m.meta.rounds.length - 1];
  const preset = presetOf(m);
  const blocked = blockedWhy();
  const pressed = await clicks();
  const ready = await readyOf(m, pressed);
  const versions: WorkshopVersion[] = [];
  for (const { x, r } of handed) versions.push(await versionOf(m, x, r, x.v === m.approved && !!ready.noClick, await notAsHandedIn(m, x.v)));
  return {
    id: m.meta.id, dir: m.dir, name: m.meta.name, type: m.meta.type, style: m.meta.style, styleName: (await modelStyles()).find((s) => s.id === m.meta.style)?.name ?? m.meta.style, status: m.status, rounds: m.meta.rounds.length,
    capped: capped(m), waits: waitsFor(m), modelers: await jobsOf(m),
    versions: versions.reverse(),
    ...(m.status === 'draft' ? { open: { v: m.lockedThrough + 1, round: last.n, asked: last.asked, by: last.by, at: last.at } } : {}),
    start: m.meta.rounds[0].start ?? 'build', jobs: await modelJobs(m).then((j) => (isDiscarded(m.meta) ? { ...j, prices: [], answered: [] } : j)),
    ...(preset ? { preset: { ...preset, ...ready } } : {}), ...(m.meta.type === 'character' ? { voice: await voiceView(m, await voiceClicks()) } : {}), universes: universesWith(m.meta.id, (await readUniverses()).universes).map((u) => u.name), discarded: isDiscarded(m.meta), deletable: deletable(m.meta), ...(blocked ? { blocked } : {}),
    source: (await fs.readdir(path.join(m.dir, 'source')).catch(() => [] as string[])).filter((n) => !n.startsWith('.')).sort(),
  };
}

export async function workshopView(id: string): Promise<WorkshopView | undefined> {
  const m = await getModel(id);
  return m && viewOf(m);
}

/** A picture or a clip of a model, for the file route: only inside a version, source/ or voice/, or a voice candidate of its bench (library/models.ts modelFile). */
export async function resolveModelFile(id: string, rel: string | null): Promise<Resolved> {
  if (!rel || rel.includes('\0')) throw new MediaError(400, 'no path');
  const type = contentTypeOf(rel);
  if (!type) throw new MediaError(415, 'not an image, video or audio file');
  const abs = await modelFile(id, rel);
  if (!abs) throw new MediaError(404, 'no such file of a model');
  const real = await limited(fs.realpath(abs));
  return { abs, real, stat: await limited(fs.stat(real)), type };
}
