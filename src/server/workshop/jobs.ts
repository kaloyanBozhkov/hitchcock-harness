// The paid jobs of a library model that wait for the owner's go. A generated start, a bought rig and a round of voices are
// quoted in the model's bench by the studio's tools (tools/fal/fallib.py quote), each with a card in the bench's
// review/cards.json that asks. In a bench nothing else covers a job, whatever Alma's command says (fallib.is_bench), and the
// tool that runs it reads the card first: only `"answer": true` lets it run, any other answer closes it. The bench is no
// film, so its cards show here alone, on the model's page (PaidJobs.tsx), and the press there is what writes the answer.
import { promises as fs } from 'node:fs';
import path from 'node:path';
import { Writer, WriteRefused } from '../actions/writes';
import { ModelRefused, type ModelEntry } from '../library/models';

export interface PaidJob {
  /** The card, "GO-FAL-C01-model-1", and its quote, "C01-model-1". */
  card: string;
  quote: string;
  /** What the tool quoted: `model`, `rig`, `voice`, `voice-clone` … */
  kind: string;
  /** "Tripo H3.1 text-to-3D" */
  service: string;
  eur: number;
  usd: number;
  /** The voices that speak them, one a request (a voice round's). */
  voices?: string[];
  /** The words that are sent, when there are any. */
  words?: string;
  /** The model's own files that are sent, by their names. */
  files: string[];
  /** What the model has spent on fal.ai, what it may, and what it will have spent after this, €. */
  budget: { spent: number; cap: number; after: number; over: boolean };
  /** The card's own price line: a press sends it back, so that a go is for the price the page showed. */
  cost: string;
}

type Loose = Record<string, unknown>;
const obj = (v: unknown): Loose => (v && typeof v === 'object' && !Array.isArray(v) ? (v as Loose) : {});
const list = (v: unknown): Loose[] => (Array.isArray(v) ? v.map(obj) : []);
const str = (v: unknown): string | undefined => (typeof v === 'string' && v.trim() ? v : undefined);
const num = (v: unknown): number | undefined => (typeof v === 'number' && Number.isFinite(v) ? v : undefined);

export const benchOf = (m: ModelEntry): string => path.join(m.dir, 'bench');

/** A file of the model's own bench as text: undefined when it is not there, or is reached through a link. */
async function ownText(m: ModelEntry, rel: string): Promise<string | undefined> {
  const file = path.join(benchOf(m), rel);
  try {
    if (await fs.realpath(file) !== path.join(await fs.realpath(m.dir), 'bench', rel)) return undefined;
    return await fs.readFile(file, 'utf8');
  } catch {
    return undefined;
  }
}
const parsed = (text: string | undefined): Loose => { try { return obj(JSON.parse(text ?? '')); } catch { return {}; } };

const CARDS = path.join('review', 'cards.json');
const CARD = /^GO-FAL-([A-Za-z0-9][A-Za-z0-9.-]*)$/;
const cardsIn = (d: Loose): Loose[] => list(d.sections).flatMap((s) => list(s.cards));

/** One card with its quote; undefined for a card that is no paid job's, or whose quote is not there or does not read. */
async function jobOfCard(m: ModelEntry, c: Loose): Promise<PaidJob | undefined> {
  const quote = CARD.exec(str(c.id) ?? '')?.[1];
  const cost = str(c.cost);
  if (!quote || !cost) return undefined;
  const q = parsed(await ownText(m, path.join('fal', 'quotes', `${quote}.json`)));
  const price = obj(q.price);
  const budget = obj(q.budget);
  const [eur, usd, cap, spent, after] = [num(price.eur), num(price.usd), num(budget.cap_eur), num(budget.spent_eur), num(budget.after_eur)];
  if (q.card !== c.id || eur === undefined || usd === undefined || cap === undefined || spent === undefined || after === undefined) return undefined;
  const inputs = list(q.items).map((i) => obj(i.input));
  const words = inputs.map((i) => str(i.prompt) ?? str(i.text)).find(Boolean);
  const voices = inputs.flatMap((i) => str(i.voice) ?? str(obj(i.voice_setting).voice_id) ?? []).map((v) => v.replace(/_/g, ' '));
  const files = inputs.flatMap((i) => Object.values(i)).flatMap((v) => str(obj(v).file) ?? []).map((f) => path.basename(f));
  return {
    card: `GO-FAL-${quote}`, quote, kind: /^[^-]+-(.+)-\d+$/.exec(quote)?.[1] ?? '', service: (str(q.service) ?? 'fal.ai').replace(/^fal\.ai · /, ''), eur, usd,
    ...(voices.length ? { voices } : {}), ...(words ? { words } : {}), files: [...new Set(files)], budget: { spent, cap, after, over: budget.over === true }, cost,
  };
}

const asks = (c: Loose): boolean => c.ask === 'go' && (c.answer === undefined || c.answer === null);

/** The jobs that wait for the owner's go, the newest first (as the tools put their cards). */
export async function paidJobs(m: ModelEntry): Promise<PaidJob[]> {
  const cards = cardsIn(parsed(await ownText(m, CARDS))).filter(asks);
  return (await Promise.all(cards.map((c) => jobOfCard(m, c)))).filter((j): j is PaidJob => !!j);
}

/** The job a press is about, as it is now: refused when it is not asked any more, or costs something else than the page said. */
export async function askedJob(m: ModelEntry, card: unknown, cost: unknown): Promise<PaidJob> {
  const c = cardsIn(parsed(await ownText(m, CARDS))).find((x) => x.id === card);
  const job = c && await jobOfCard(m, c);
  if (!c || !job) throw new ModelRefused('That paid job is not there any more: look again', 404);
  if (!asks(c)) throw new ModelRefused('That paid job is answered already: look again');
  if (job.cost !== cost) throw new ModelRefused('The price changed since this page loaded it: look again. Nothing was paid');
  return job;
}

/** The press written onto the card, which the tool reads before it pays: `true` for the go, and anything else closes it. */
export async function answerJob(m: ModelEntry, job: PaidJob, yes: boolean, w: Writer): Promise<void> {
  const before = await ownText(m, CARDS);
  const data = parsed(before);
  const c = cardsIn(data).find((x) => x.id === job.card);
  if (before === undefined || !c || !asks(c)) throw new ModelRefused('That paid job is answered already: look again');
  c.answer = yes ? true : { option: 'no', note: 'Not now, pressed on the model’s page', at: new Date().toISOString() };
  try {
    await w.replaceWhole(path.join(benchOf(m), CARDS), before, `${JSON.stringify(data, null, 1)}\n`, `${job.card}: ${yes ? 'go' : 'not now'}`);
  } catch (e) {
    if (e instanceof WriteRefused) throw new ModelRefused('The model’s cards were being written at that moment. Nothing was paid; press again');
    throw e;
  }
}

/** The command that runs a job after its go, from the studio folder: each tool runs what it quoted. */
export async function runWords(m: ModelEntry, job: PaidJob): Promise<string> {
  const bench = benchOf(m);
  const py = '.venv/bin/python tools';
  if (await ownText(m, path.join('voices', 'fal', `${job.quote}.plan.json`)) !== undefined) return `FILM="${bench}" ${py}/voices/fal_tts.py run --quote ${job.quote}`;
  if (job.kind === 'model') return `${py}/blender/generate.py run "${bench}" --quote ${job.quote}`;
  if (job.kind === 'rig') return `${py}/blender/rig_meshy.py run "${bench}" --quote ${job.quote}`;
  return `${py}/fal/fal.py run "${bench}" --quote ${job.quote} (with the --out and --name its tool gives)`;
}
