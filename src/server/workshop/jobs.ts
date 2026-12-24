// The paid jobs of a library model: those that wait for the owner's go, and how the answered ones went. A generated start, a bought rig and a round of voices are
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
import { jobClicks } from './click';
import { Writer, WriteRefused } from '../actions/writes';
import { ModelRefused, type ModelEntry } from '../library/models';
import { voiceName } from '../../lib/workshop';

export interface PaidJob {
  /** Its place among the model's jobs, the oldest first: it keeps it whatever becomes of it. */
  order: number;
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
  /** The quote of an earlier job for the same that may have been paid for and lost (fallib.py _maybe_paid). */
  lost?: string;
  /** The sum over all that was quoted: a press sends it back, so that a go is for what the page showed. */
  sum: string;
}

/** A job after the owner's yes, until what it made is on the page. `given`: not sent yet; `unknown`: it may have been sent and
 *  paid for, and nothing came back; `changed`: it is no longer what was quoted, or no press of the owner's is behind its
 *  answer, so the tools will not run it. */
export interface JobLine { quote: string; card: string; order: number; kind: string; service: string; eur?: number; usd?: number; voices?: string[]; state: 'given' | 'making' | 'done' | 'failed' | 'unknown' | 'changed'; /** A batch, by its items: how many it has, and how many are made, failed or lost, with what those made and those lost come to, €. */ batch?: { of: number; made: number; failed: number; lost: number; /** Not sent: nothing sends them once one of the batch is lost. */ unsent: number; /** The voices of each, by name. */ names?: { failed: string[]; lost: string[]; unsent: string[] }; madeEur: number; lostEur: number }; /** When the owner said yes. */ at?: string; /** In plain words: what stands in its way, or what went wrong. */ why?: string }
/** `spent` and `cap`: what the model has cost on fal.ai by now, and its limit, €. */
export interface ModelJobs { prices: PaidJob[]; answered: JobLine[]; spent: number; cap: number }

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

const time = (v: unknown): number => Date.parse(str(v) ?? '') || 0;
const kindOf = (quote: string): string => /^[^-]+-(.+)-\d+$/.exec(quote)?.[1] ?? '';
const serviceOf = (q: Loose): string => (str(q.service) ?? 'fal.ai').replace(/^fal\.ai · /, '');
const voicesOf = (inputs: Loose[]): string[] => inputs.flatMap((i) => str(i.voice) ?? str(obj(i.voice_setting).voice_id) ?? []).map(voiceName);
const OFFERED = ['id', 'card', 'made', 'for', 'label', 'what', 'endpoint', 'service', 'items', 'price', 'asks', 'go', 'lost'];

/** One card with its quote; undefined for a card that is no paid job's, or whose quote is not there, does not read, or is not
 *  what the card was written for any more. */
async function jobOfCard(m: ModelEntry, c: Loose, order: number, spent: number): Promise<PaidJob | undefined> {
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
  const after = spent + eur;
  const inputs = list(o.items).map((i) => obj(i.input));
  const words = inputs.map((i) => str(i.prompt) ?? str(i.text)).find(Boolean);
  const voices = voicesOf(inputs);
  const files = inputs.flatMap((i) => Object.values(i)).flatMap((v) => str(obj(v).file) ?? []).map((f) => path.basename(f));
  return {
    order, card: `GO-FAL-${quote}`, quote, kind: kindOf(quote), service: serviceOf(o), eur, usd, ...(voices.length ? { voices } : {}),
    ...(words ? { words } : {}), ...(str(o.lost) ? { lost: str(o.lost) } : {}), files: [...new Set(files)], budget: { spent, cap, after, over: after > cap + 1e-9, said: o.over === true }, sum,
  };
}

const asks = (c: Loose): boolean => c.ask === 'go' && (c.answer === undefined || c.answer === null);

/** Seconds after which a request that was claimed and never written down counts as lost (fallib.py CLAIM_FRESH). */
const CLAIM_FRESH = 300;

/** The items of a quote as they stand, by the quote's own record and the files a run leaves in fal/sent/ before it sends. */
async function itemStates(m: ModelEntry, quote: string, q: Loose): Promise<{ states: string[]; lost: number[]; lostAt: number }> {
  const lost: number[] = [];
  let lostAt = 0;
  const states = await Promise.all(list(q.jobs).map(async (j, i) => {
    if (j.state !== 'quoted') return str(j.state) ?? '';
    const claim = await fs.stat(path.join(benchOf(m), 'fal', 'sent', `${quote}.${String(j.item)}`)).catch(() => undefined);
    if (!claim) return 'quoted';
    if (Date.now() - claim.mtimeMs < CLAIM_FRESH * 1000) return 'submitted';
    lost.push(i);
    lostAt = Math.max(lostAt, claim.mtimeMs);
    return 'unknown';
  }));
  return { states, lost, lostAt };
}

/** The states the tools give a job (fallib.py). */
const STATES = ['quoted', 'submitted', 'done', 'failed', 'unknown'];
const FAILED: Record<string, string> = { service_unavailable: 'The service was too busy.', content_policy_violation: 'The service refused the words or the picture.' };

/** Every paid job of the model that still says something to the owner, each kind, the oldest first. */
export async function modelJobs(m: ModelEntry): Promise<ModelJobs> {
  const fal = falSettings();
  const cards = cardsIn(parsed(await ownText(m, CARDS))).reverse().filter((c) => CARD.test(str(c.id) ?? ''));
  const quotes = await Promise.all(cards.map(async (c) => parsed(await ownText(m, path.join('fal', 'quotes', `${CARD.exec(String(c.id))![1]}.json`)))));
  const items = await Promise.all(cards.map((c, i) => itemStates(m, CARD.exec(String(c.id))![1], quotes[i])));
  const each = (q: Loose, i: number): number => (num((Array.isArray(obj(q.price).per_item_usd) ? (obj(q.price).per_item_usd as unknown[]) : [])[i]) ?? 0) * (num(obj(q.price).eur_per_usd) ?? fal.eurPerUsd);
  const spent = spentIn((await ownText(m, 'spend.md')) ?? '', fal.eurPerUsd) + items.reduce((n, x, k) => n + x.lost.reduce((a, i) => a + each(quotes[k], i), 0), 0);
  const said = /^[ \t>*-]*fal budget\**[ \t]*:[ \t*]*(?:€[ \t]*(\d+(?:\.\d+)?)|(\d+(?:\.\d+)?)[ \t]*(?:€|EUR))/im.exec((await ownText(m, 'brief.md')) ?? '');
  const cap = Number(said?.[1] ?? said?.[2] ?? fal.budgetEur);
  const presses = (await jobClicks()).filter((x) => x.model === path.basename(m.dir));
  const handed = Math.max(0, ...m.meta.rounds.map((r) => (r.handed ? Date.parse(r.handed) : 0)));
  const stem = (k: number): string => String(cards[k].id).replace(/-\d+$/, '');
  // one quoted after `ended`: the cards of one round are quoted together, each for another service, and none stands for another
  const later = (k: number, ended: number, yes: boolean): boolean => cards.some((c, n) => n > k && stem(n) === stem(k) && time(quotes[n].made) > ended && (!yes || c.answer === true));
  const prices: PaidJob[] = [];
  const answered: JobLine[] = [];
  for (const [k, c] of cards.entries()) {
    const open = asks(c);
    if (!open && c.answer !== true) continue;
    const quote = CARD.exec(String(c.id))![1];
    const q = quotes[k];
    const { states } = items[k];
    // the quote's jobs are one for each item, in states the tools write; and none was touched before the answer
    const whole = states.length > 0 && states.length === list(q.items).length && list(q.jobs).every((j, i) => j.item === i + 1) && states.every((s) => (open ? s === 'quoted' : STATES.includes(s)));
    const job = whole ? await jobOfCard(m, c, k, spent) : undefined;
    if (open && job) { prices.push(job); continue; }
    const press = presses.findLast((x) => x.quote === quote && x.sum === c.sum);
    const any = (...s: string[]) => states.some((x) => s.includes(x));
    const state: JobLine['state'] = open || !whole ? 'changed' : any('unknown') ? 'unknown' : any('submitted') || (any('quoted') && any('done', 'failed')) ? 'making' : any('failed') ? 'failed' : !any('quoted') ? 'done' : job && press ? 'given' : 'changed';
    const kind = kindOf(quote);
    const ended = Math.max(items[k].lostAt, ...list(q.jobs).map((j) => time(j.finished) || time(j.submitted))) || time(press?.at) || time(q.made);
    // what it made is on the page, or a later one for the same has taken its place
    if ((state === 'done' && kind.startsWith('voice')) || (state !== 'given' && state !== 'making' && ((ended > 0 && handed > ended) || later(k, ended, !open)))) continue;
    const failed = list(q.jobs).find((j) => j.state === 'failed');
    const why = state === 'failed' ? FAILED[str(failed?.error_type) ?? ''] ?? (str(failed?.error) ? `fal.ai said: ${str(failed?.error)!.slice(0, 200)}` : undefined)
      : state === 'changed' ? (open ? 'What was quoted changed since, so this price no longer holds.' : job ? 'It has an answer that no press of yours made, so it will not run.' : 'It changed after your yes, so it will not run.')
        : state === 'given' && job!.budget.over && !job!.budget.said ? 'It would now take the model past its limit, so it will not run.' : undefined;
    const total = (s: string): [number, number] => states.reduce<[number, number]>(([n, sum], x, i) => (x === s ? [n + 1, sum + each(q, i)] : [n, sum]), [0, 0]);
    const [[made, madeEur], [lost, lostEur], [broke]] = [total('done'), total('unknown'), total('failed')];
    const eur = job?.eur ?? num(obj(q.price).eur);
    const usd = job?.usd ?? num(obj(q.price).usd);
    const voices = job?.voices ?? voicesOf(list(q.items).map((i) => obj(i.input)));
    const named = (s: string): string[] => voices.filter((_, i) => states[i] === s);
    answered.push({ quote, card: String(c.id), order: k, kind, service: serviceOf(q), ...(eur !== undefined ? { eur } : {}), ...(usd !== undefined ? { usd } : {}), ...(voices.length ? { voices } : {}), state, ...(whole && states.length > 1 ? { batch: { of: states.length, made, failed: broke, lost, unsent: total('quoted')[0], ...(voices.length === states.length ? { names: { failed: named('failed'), lost: named('unknown'), unsent: named('quoted') } } : {}), madeEur, lostEur } } : {}), ...(press ? { at: press.at } : {}), ...(why ? { why } : {}) });
  }
  return { prices, answered, spent: Math.round(spent * 1e6) / 1e6, cap };
}

/** The job a press is about, as it is now: refused when it is not asked any more, is not what the page showed, or (a yes)
 *  would now go past the model's limit without its quote having said so. */
export async function askedJob(m: ModelEntry, card: unknown, sum: unknown, yes: boolean): Promise<PaidJob> {
  const c = cardsIn(parsed(await ownText(m, CARDS))).find((x) => x.id === card);
  if (!c) throw new ModelRefused('That paid job is not there any more: look again', 404);
  if (!asks(c)) throw new ModelRefused('That paid job is answered already: look again');
  const job = (await modelJobs(m)).prices.find((x) => x.card === card);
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
  c.answer = yes ? true : { option: 'no', note: 'No, pressed on the model’s page', at: new Date().toISOString() };
  try {
    await w.replaceWhole(path.join(benchOf(m), CARDS), before, `${JSON.stringify(data, null, 1)}\n`, `${job.card}: ${yes ? 'go' : 'not now'}`);
  } catch (e) {
    if (e instanceof WriteRefused) throw new ModelRefused('The model’s cards were being written at that moment. Nothing was paid; press again');
    throw e;
  }
}

/** The command that runs a job after its go, from the studio folder: each tool runs what it quoted. */
export async function runWords(m: ModelEntry, job: Pick<PaidJob, 'quote' | 'kind'>): Promise<string> {
  const bench = benchOf(m);
  const py = '.venv/bin/python tools';
  if (await ownText(m, path.join('voices', 'fal', `${job.quote}.plan.json`)) !== undefined) return `FILM="${bench}" ${py}/voices/fal_tts.py run --quote ${job.quote}`;
  if (job.kind === 'model') return `${py}/blender/generate.py run "${bench}" --quote ${job.quote}`;
  if (job.kind === 'rig') return `${py}/blender/rig_meshy.py run "${bench}" --quote ${job.quote}`;
  return `${py}/fal/fal.py run "${bench}" --quote ${job.quote} (with the --out and --name its tool gives)`;
}
