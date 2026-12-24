// The paid jobs of a library model that wait for the owner's go. A generated start, a bought rig and a round of voices are
// quoted in the model's bench by the studio's tools (tools/fal/fallib.py quote), each with a card in the bench's
// review/cards.json that asks. In a bench nothing else covers a job, whatever Alma's command says (fallib.is_bench), and the
// tool that runs it reads the card first: only `"answer": true` lets it run, any other answer closes it. The bench is no
// film, so its cards show here alone, on the model's page (PaidJobs.tsx), and the press there is what writes the answer.
// A go is for the job as it was quoted. The quote keeps that as one text (`sealed`: the words, the files' sums, the service,
// the price) and the card has the text's sum. The page shows what the text says and sends the sum back; the press is logged with
// it (click.ts); and the tool pays only when the text, the card, the logged press and the quote as it is then all agree, and the
// model is still within its limit (fallib.py _bench_gate).
import { createHash } from 'node:crypto';
import { promises as fs } from 'node:fs';
import path from 'node:path';
import { isDeepStrictEqual } from 'node:util';
import { falSettings } from '../fal';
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
  /** What the model has spent on fal.ai by now, what it may, and what it will have spent after this, €. `over`: that is past
   *  what it may; `said`: the quote says so itself, so a yes is a yes to that. */
  budget: { spent: number; cap: number; after: number; over: boolean; said: boolean };
  /** The sum over all that was quoted: a press sends it back, so that a go is for what the page showed. */
  sum: string;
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
/** What the model has spent on fal.ai by now, €: the fal.ai rows of the bench's spend.md, as fallib.spent counts them. */
function spentIn(text: string, eurPerUsd: number): number {
  let [head, sum] = [undefined as string[] | undefined, 0];
  for (const line of text.split('\n')) {
    if (!line.trimStart().startsWith('|')) continue;
    const cells = line.trim().replace(/^\||\|$/g, '').split('|').map((c) => c.trim());
    const lower = cells.map((c) => c.toLowerCase());
    if (!head) { if (lower.includes('date') && lower.includes('cost')) head = lower; continue; }
    if (!cells[head.indexOf('service')]?.startsWith('fal.ai')) continue;
    const cost = cells[head.indexOf('cost')] ?? '';
    sum += Number(/\(€\s*(\d+(?:\.\d+)?)\)/.exec(cost)?.[1] ?? Number(/\$\s*(\d+(?:\.\d+)?)/.exec(cost)?.[1] ?? 0) * eurPerUsd);
  }
  return Math.round(sum * 1e6) / 1e6;
}

const cardsIn = (d: Loose): Loose[] => list(d.sections).flatMap((s) => list(s.cards));

const OFFERED = ['id', 'card', 'made', 'for', 'label', 'what', 'endpoint', 'service', 'items', 'price', 'asks', 'go'];

/** One card with its quote; undefined for a card that is no paid job's, or whose quote is not there, does not read, or is not
 *  what the card was written for any more. */
async function jobOfCard(m: ModelEntry, c: Loose): Promise<PaidJob | undefined> {
  const quote = CARD.exec(str(c.id) ?? '')?.[1];
  const sum = str(c.sum);
  if (!quote || !sum) return undefined;
  const q = parsed(await ownText(m, path.join('fal', 'quotes', `${quote}.json`)));
  const sealed = str(q.sealed) ?? '';
  const o = parsed(sealed);
  if (`sha256:${createHash('sha256').update(sealed).digest('hex')}` !== sum || o.model !== path.basename(m.dir) || o.id !== quote || o.card !== c.id
    || !OFFERED.every((k) => isDeepStrictEqual(o[k] ?? null, q[k] ?? null))) return undefined;
  const price = obj(o.price);
  const [eur, usd, cap] = [num(price.eur), num(price.usd), num(o.cap_eur)];
  if (eur === undefined || usd === undefined || cap === undefined) return undefined;
  const spent = spentIn((await ownText(m, 'spend.md')) ?? '', falSettings().eurPerUsd);
  const after = spent + eur;
  const inputs = list(o.items).map((i) => obj(i.input));
  const words = inputs.map((i) => str(i.prompt) ?? str(i.text)).find(Boolean);
  const voices = inputs.flatMap((i) => str(i.voice) ?? str(obj(i.voice_setting).voice_id) ?? []).map((v) => v.replace(/_/g, ' '));
  const files = inputs.flatMap((i) => Object.values(i)).flatMap((v) => str(obj(v).file) ?? []).map((f) => path.basename(f));
  return {
    card: `GO-FAL-${quote}`, quote, kind: /^[^-]+-(.+)-\d+$/.exec(quote)?.[1] ?? '', service: (str(o.service) ?? 'fal.ai').replace(/^fal\.ai · /, ''), eur, usd,
    ...(voices.length ? { voices } : {}), ...(words ? { words } : {}), files: [...new Set(files)], budget: { spent, cap, after, over: after > cap + 1e-9, said: o.over === true }, sum,
  };
}

const asks = (c: Loose): boolean => c.ask === 'go' && (c.answer === undefined || c.answer === null);

/** The jobs that wait for the owner's go, the newest first (as the tools put their cards). */
export async function paidJobs(m: ModelEntry): Promise<PaidJob[]> {
  const cards = cardsIn(parsed(await ownText(m, CARDS))).filter(asks);
  return (await Promise.all(cards.map((c) => jobOfCard(m, c)))).filter((j): j is PaidJob => !!j);
}

/** The job a press is about, as it is now: refused when it is not asked any more, is not what the page showed, or (a yes)
 *  would now go past the model's limit without its quote having said so. */
export async function askedJob(m: ModelEntry, card: unknown, sum: unknown, yes: boolean): Promise<PaidJob> {
  const c = cardsIn(parsed(await ownText(m, CARDS))).find((x) => x.id === card);
  if (!c) throw new ModelRefused('That paid job is not there any more: look again', 404);
  if (!asks(c)) throw new ModelRefused('That paid job is answered already: look again');
  const job = await jobOfCard(m, c);
  if (!job || job.sum !== sum) throw new ModelRefused('This paid job changed since the page loaded it: look again, or ask Alma for its price once more. Nothing was paid');
  if (yes && job.budget.over && !job.budget.said) throw new ModelRefused(PAST);
  return job;
}

/** Why a yes is refused that would take the model past its limit when the price was asked before that was so. */
const PAST = 'Nothing was paid: this would now take the model past its limit, which its price did not say. Ask Alma for the price once more';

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
