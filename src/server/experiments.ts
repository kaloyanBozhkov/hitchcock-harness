// Experiments (a menu item, and the whole list of experiments made): one shot made again in two or three ways, side by side, to see which way gives the wanted result. Each
// experiment is a folder outside the film folders, `<root>/<id>/experiment.json` with its media next to it. The root is
// an `experiments` folder beside the `films` folder the app reads (`<studio>/assets/experiments`), or HARNESS_EXPERIMENTS_DIR. Read-only: the pages show what the files say.
// The folder can be slow or absent: every read has a time limit, and a folder that is missing or not answering gives an
// empty list with a note, never a hang. A broken experiment.json gives its row with a quiet "could not read" line.
import { promises as fs } from 'node:fs';
import path from 'node:path';
import { harnessConfig } from './config';
import { contentTypeOf, limited, MediaError, type Resolved } from './media';
import { variantName } from '../lib/experiment-name';

export type ExperimentStatus = 'planned' | 'running' | 'done';
export const STATUSES: readonly ExperimentStatus[] = ['planned', 'running', 'done'];

export interface SentItem { kind: 'video' | 'image' | 'text'; label?: string; file?: string; text?: string }
export interface Variant {
  key: string; name?: string; how?: string; sent: SentItem[]; prompt?: string; result?: string; cost?: string; notes?: string;
}
export interface Experiment {
  id: string;
  title: string;
  question?: string;
  date?: string;
  film?: string;
  shot?: string;
  status?: ExperimentStatus;
  original?: string;
  variants: Variant[];
  winner?: string;
  verdict?: string;
}
/** A row of the list: what the json says, or the reason it could not be read. */
export interface ExperimentRow {
  id: string;
  title: string;
  question?: string;
  date?: string;
  film?: string;
  shot?: string;
  status?: ExperimentStatus;
  cost?: string;
  winnerName?: string;
  variants: number;
  /** How many ways have a result named: none means the costs are what it is expected to cost. */
  made: number;
  /** When some ways are made: what the others are expected to cost on top of `cost`. */
  expected?: string;
  /** Why it could not be read: "experiment.json is not valid JSON (…)" */
  broken?: string;
  /** The reader's own words about a broken file (the JSON parser's message), for the experiment's page. */
  detail?: string;
  /** How many asking cards of its film wait for the user on it (experimentAsks.ts); absent when none. */
  waiting?: number;
}
export interface ExperimentList { root: string; items: ExperimentRow[]; note?: string }
/** One experiment, with which of the files it names are in its folder. */
export interface ExperimentView { root: string; id: string; experiment?: Experiment; broken?: string; detail?: string; present: Record<string, boolean>; total?: string; expected?: string }

export const EXPERIMENT_FILE = 'experiment.json';
/** How long one read of the drive may take before the page gives up on it. */
const READ_MS = Number(process.env.HARNESS_EXPERIMENTS_MS || 3000);

/** `<film repo>/assets/experiments` (beside the films folder, `<film repo>/assets/films`), or HARNESS_EXPERIMENTS_DIR. */
export function experimentsRoot(): string {
  const env = process.env.HARNESS_EXPERIMENTS_DIR?.trim();
  return env ? path.resolve(env) : path.join(harnessConfig().filmRepo, 'assets', 'experiments');
}

/** A folder name that can be an experiment's id: one plain name, no path, not hidden. */
export function validId(id: unknown): id is string {
  return typeof id === 'string' && id.length > 0 && id.length <= 200 && !id.startsWith('.') && !/[/\\\0]/.test(id);
}

// ---- Reading the json: every field optional but the title, every wrong type dropped, never a throw

const str = (v: unknown): string | undefined => (typeof v === 'string' && v.trim() ? v.trim() : typeof v === 'number' ? String(v) : undefined);

function sentItem(v: unknown): SentItem | undefined {
  if (!v || typeof v !== 'object') return undefined;
  const o = v as Record<string, unknown>;
  const file = str(o.file);
  const text = typeof o.text === 'string' && o.text.trim() ? o.text : undefined;
  const kind = o.kind === 'video' || o.kind === 'image' || o.kind === 'text' ? o.kind : text && !file ? 'text' : file ? (contentTypeOf(file)?.startsWith('video/') ? 'video' : 'image') : undefined;
  if (!kind || (!file && !text)) return undefined;
  return { kind, label: str(o.label), file, text };
}

function variant(v: unknown, i: number): Variant | undefined {
  if (!v || typeof v !== 'object') return undefined;
  const o = v as Record<string, unknown>;
  return {
    key: str(o.key) ?? String.fromCharCode(97 + (i % 26)),
    name: str(o.name), how: str(o.how),
    sent: Array.isArray(o.sent) ? o.sent.map(sentItem).filter((x): x is SentItem => !!x) : [],
    prompt: typeof o.prompt === 'string' && o.prompt.trim() ? o.prompt : undefined,
    result: str(o.result), cost: str(o.cost), notes: str(o.notes),
  };
}

/** The parsed json → an Experiment, or the reason it is not one. */
export function parseExperiment(id: string, text: string): { experiment?: Experiment; broken?: string; detail?: string } {
  let j: unknown;
  try {
    j = JSON.parse(text);
  } catch (e) {
    return { broken: 'its file is broken or incomplete', detail: `${EXPERIMENT_FILE}: ${(e as Error).message.slice(0, 160)}` };
  }
  if (!j || typeof j !== 'object' || Array.isArray(j)) return { broken: 'its file has no title' };
  const o = j as Record<string, unknown>;
  const title = str(o.title);
  if (!title) return { broken: 'its file has no title' };
  const status = typeof o.status === 'string' && (STATUSES as readonly string[]).includes(o.status.toLowerCase()) ? (o.status.toLowerCase() as ExperimentStatus) : undefined;
  return {
    experiment: {
      id, title, question: str(o.question), date: str(o.date), film: str(o.film), shot: str(o.shot), status,
      original: str(o.original),
      variants: Array.isArray(o.variants) ? o.variants.map(variant).filter((x): x is Variant => !!x) : [],
      winner: str(o.winner), verdict: str(o.verdict),
    },
  };
}

/** The variants' costs added up per unit: "15 credits" + "30 credits" → "45 credits"; "$1.20" and "15 credits" →
 *  "15 credits + $1.20". A cost that is not a number with a unit is left out of the sum and the total says "at least". */
export function totalCost(costs: (string | undefined)[]): string | undefined {
  const sums = new Map<string, number>();
  let some = false;
  let unread = false;
  for (const c of costs) {
    if (!c) continue;
    some = true;
    const m = /^\s*(\$|€|£)?\s*(\d+(?:,\d{3})*(?:[.,]\d+)?)\s*(.*)$/.exec(c);
    if (!m) { unread = true; continue; }
    const unit = m[1] ? `${m[1]}` : m[3].trim();
    sums.set(unit, (sums.get(unit) ?? 0) + Number(m[2].replace(/,(?=\d{3}\b)/g, '').replace(',', '.')));
  }
  if (!some) return undefined;
  if (!sums.size) return undefined;
  const round = (n: number) => String(Math.round(n * 100) / 100);
  const parts = [...sums].map(([unit, n]) => (/^[$€£]$/.test(unit) ? `${unit}${n.toFixed(2)}` : unit ? `${round(n)} ${unit}` : round(n)));
  return `${unread ? 'at least ' : ''}${parts.join(' + ')}`;
}

/** What it cost: the ways made (or, when none is, what all of them are expected to cost), and what the ways not made
 *  yet are expected to cost on top, when some are made. */
export function costOf(e: Experiment): { cost?: string; expected?: string } {
  const made = e.variants.filter((v) => v.result);
  const todo = e.variants.filter((v) => !v.result);
  const total = totalCost((made.length ? made : todo).map((v) => v.cost));
  const expected = made.length ? totalCost(todo.map((v) => v.cost)) : undefined;
  return { ...(total ? { cost: total } : {}), ...(expected ? { expected } : {}) };
}

export const winnerName = (e: Experiment): string | undefined => {
  if (!e.winner) return undefined;
  const v = e.variants.find((x) => x.key === e.winner);
  return v ? variantName(v) : e.winner;
};

/** A date the list can sort by: YYYY-MM-DD as the recipe asks, or any other form Date.parse reads. */
function dayOf(date?: string): string | undefined {
  if (!date) return undefined;
  if (/^\d{4}-\d{2}-\d{2}/.test(date)) return date.slice(0, 10);
  const t = Date.parse(date);
  return Number.isNaN(t) ? undefined : new Date(t).toISOString().slice(0, 10);
}

/** Newest first: by date, then by id; rows without a date they can be sorted by last. */
export function byNewest(a: { id: string; date?: string }, b: { id: string; date?: string }): number {
  const da = dayOf(a.date);
  const db = dayOf(b.date);
  if (da && db && da !== db) return db.localeCompare(da);
  if (!!da !== !!db) return da ? -1 : 1;
  return b.id.localeCompare(a.id);
}

/** A failed read in plain words (limited() has turned the error code into a status and a message). */
const reason = (e: unknown): string => {
  if (!(e instanceof MediaError)) return 'could not be opened';
  if (e.status === 404) return 'is not there';
  if (e.status === 503 && /macOS/.test(e.message)) return 'is not open to the app (macOS: Privacy & Security → Files and Folders)';
  if (e.status === 503) return 'did not answer in time (is the drive connected?)';
  return 'could not be opened';
};

async function readOne(root: string, id: string): Promise<{ experiment?: Experiment; broken?: string; detail?: string }> {
  let text: string;
  try {
    // a real folder, not a link to somewhere else on the Mac
    const st = await limited(fs.lstat(path.join(root, id)), READ_MS);
    if (!st.isDirectory()) return { broken: st.isSymbolicLink() ? 'it is a link, not a folder' : 'it is not a folder' };
    text = await limited(fs.readFile(path.join(root, id, EXPERIMENT_FILE), 'utf8'), READ_MS);
  } catch (e) {
    return { broken: `its file ${reason(e)}` };
  }
  return parseExperiment(id, text);
}

/** Every experiment folder under the root, newest first. Never throws. */
export async function listExperiments(root = experimentsRoot()): Promise<ExperimentList> {
  let names: string[];
  try {
    if (!(await limited(fs.stat(root), READ_MS)).isDirectory()) return { root, items: [], note: 'The experiments folder is a file, not a folder.' };
    const entries = await limited(fs.readdir(root, { withFileTypes: true }), READ_MS);
    // real folders only: a link could point anywhere on the Mac
    names = entries.filter((d) => d.isDirectory() && validId(d.name)).map((d) => d.name);
  } catch (e) {
    const why = reason(e);
    return { root, items: [], note: why === 'is not there' ? 'No experiments yet.' : `The experiments folder ${why}.` };
  }
  const read = await Promise.all(names.map(async (id) => ({ id, ...(await readOne(root, id)) })));
  const items: ExperimentRow[] = read.map(({ id, experiment: e, broken, detail }) => (e ? {
    id, title: e.title, question: e.question, date: e.date, film: e.film, shot: e.shot, status: e.status,
    ...costOf(e), winnerName: winnerName(e), variants: e.variants.length,
    made: e.variants.filter((v) => v.result).length,
  } : { id, title: id, date: /^\d{4}-\d{2}-\d{2}/.exec(id)?.[0], variants: 0, made: 0, broken, detail }));
  return { root, items: items.sort(byNewest) };
}

/** The files an experiment names: the original, each variant's result and each file sent. */
export function namedFiles(e: Experiment): string[] {
  const out = new Set<string>();
  if (e.original) out.add(e.original);
  for (const v of e.variants) {
    if (v.result) out.add(v.result);
    for (const s of v.sent) if (s.file) out.add(s.file);
  }
  return [...out];
}

/** One experiment, and which of its files are in its folder (a file outside the folder counts as missing). */
export async function readExperiment(id: string, root = experimentsRoot()): Promise<ExperimentView> {
  if (!validId(id)) return { root, id: String(id), broken: 'its name is not a folder’s name', present: {} };
  const { experiment, broken, detail } = await readOne(root, id);
  const present: Record<string, boolean> = {};
  if (experiment) {
    await Promise.all(namedFiles(experiment).map(async (f) => {
      try { await resolveExperimentFile(id, f, root); present[f] = true; } catch { present[f] = false; }
    }));
  }
  const c = experiment ? costOf(experiment) : {};
  return { root, id, experiment, broken, detail, present, total: c.cost, expected: c.expected };
}

const inside = (p: string, dir: string): boolean => p.startsWith(dir.endsWith(path.sep) ? dir : dir + path.sep);

/** A file of an experiment, for the media route: `rel` must be a plain relative path inside the experiment's folder
 *  (no `..`, not absolute), and its real location, after links, must still be inside that folder. */
export async function resolveExperimentFile(id: string, rel: string | null, root = experimentsRoot()): Promise<Resolved> {
  if (!validId(id)) throw new MediaError(400, 'not an experiment’s name');
  if (!rel || rel.includes('\0') || rel.includes('\\')) throw new MediaError(400, 'no path');
  if (path.isAbsolute(rel) || rel.split('/').some((s) => s === '..')) throw new MediaError(403, 'outside the experiment’s folder');
  const type = contentTypeOf(rel);
  if (!type) throw new MediaError(415, 'not an image, video or audio file');
  const dir = path.join(root, id);
  const abs = path.join(dir, path.normalize(rel));
  if (!inside(abs, dir)) throw new MediaError(403, 'outside the experiment’s folder');
  const realRoot = await limited(fs.realpath(root), READ_MS);
  const realDir = await limited(fs.realpath(dir), READ_MS);
  if (!inside(realDir, realRoot)) throw new MediaError(403, 'outside the experiments folder');
  const real = await limited(fs.realpath(abs), READ_MS);
  if (!inside(real, realDir)) throw new MediaError(403, 'outside the experiment’s folder');
  const stat = await limited(fs.stat(real), READ_MS);
  if (!stat.isFile()) throw new MediaError(404, 'not a file');
  return { abs, real, stat, type };
}


// Cards tied to an experiment: the pure helpers live in lib/experiment-asks.ts, so the pages use them too.
export { asksOfExperiment, EXPERIMENT_MEDIA_PREFIX, experimentMediaPath, parseExperimentMediaPath } from '../lib/experiment-asks';
