// The Workshop's buttons (POST /api/workshop and /api/workshop/<id>/<button>), each the owner's own click (click.ts):
// - New model: model.py new and model.py bench make the model and its working film, the attached pictures go into its
//   source/, and the library's Alma is asked to send `modeler · <name>` for round 1 (recipes/model.md). One that starts
//   from a file has a copy of it there; one that is generated is quoted first, and nothing is paid before the go;
// - Yes, or No, on a paid job's price (jobs.ts): the press is written on its quote card and logged, and Alma runs it;
// - Notes: the next round, and the same ask; past the cap (rounds.ts) only with the owner's yes. They name the version they
//   were written on, and are refused when a newer one was handed in meanwhile;
// - Ask again: the same ask for a round nobody is at work on;
// - Take it back: an approval their assistant made for them (assistant.ts), logged as an approval is;
// - Approve: the version, logged with where the click came from before it is made. The approved version once more, when no
//   click stands behind its approval, logs the click and changes nothing else. Nothing is sent to Alma;
// - Ask for voices: the library's Alma is asked to quote a round of voices in the model's bench. Nothing is paid until
//   the owner's go on the quote's card, on the model's page;
// - Use this voice: the default voice, logged and made as an approval is (voice.ts says which voices may be one);
// - Discard, bring back, delete: library/models.ts. Discarding while a round is open tells Alma to stop its Modeler. One deleted
//   for good goes out of every universe, since its id can be given again;
// - New universe, and Change: universe.py makes and changes them (src/server/library/universes.ts). A new model may start in one.
// Only characters: a prop cannot be published yet (#121).
import { lstatSync, promises as fs } from 'node:fs';
import path from 'node:path';
import { defuse } from '@/lib/defuse';
import { FROM_MAX, HEIGHT_MAX, HEIGHT_MIN, isModelFile, isPicture, MODEL_FILES, NAME_MAX, STARTS, WORDS_MAX, heightWarning, voicesComing, ASSISTANT_NAME_MAX, type Assistant, type Start } from '@/lib/workshop';
import { pythonBin, studioDir } from '../config';
import { latin } from '@/lib/latin';
import { projectName } from '@/lib/project';
import { isHow } from '@/lib/how';
import { UNIVERSE_NAME_MAX, universesWith, type Universe } from '@/lib/universe';
import { runTool } from '../actions/newFilm';
import { Writer } from '../actions/writes';
import { asRecord } from '../films/util';
import { addNotes, approveModel, deleteModel, discardModel, getModel, handedInAs, isDiscarded, madeForYou, ModelRefused, modelsRoot, notAsHandedIn, ownFile, setVoice, takeBack, type ModelEntry } from '../library/models';
import { readJson } from '../library/sources';
import { LIBRARY_ID, libraryId, libraryReachable, LibraryUnavailable } from '../library/store';
import { readUniverses, universesRoot } from '../library/universes';
import { adoptPending, missingPending, pendingThread } from '../uploads';
import { assistantName, assistantNow, setAssistant } from './assistant';
import { clicks, logApproval, originOf, voiceClicks } from './click';
import { answerJob, askedJob, modelJobs, runWords, type PaidJob } from './jobs';
import { behindOf } from './ready';
import { giveVoice, keepOnPage, nextRound, noRound, voiceChosen, voiceNow, voiceView } from './voice';
import { capped } from './rounds';
import { blockedWhy, generateStart, jobOf, MODEL_RECIPE, modelStyles, viewOf, type WorkshopView } from './view';

/** The thread the Workshop's Alma answers in: the library's. */
export const WORKSHOP_THREAD = 'library';

export class WorkshopError extends Error {
  constructor(message: string, readonly status = 400) { super(message); }
}

/** `untold`: why Alma did not get the message, when she did not; what the button does itself is done all the same. */
export interface Done { view: WorkshopView; untold?: string }

const show = (abs: string): string => { const r = path.relative(studioDir(), abs); return r.startsWith('..') ? abs : r; };
const writer = (action: string): Writer => new Writer(`workshop ${action}`, show);

async function tell(message: string): Promise<string | undefined> {
  try {
    const { sendToAlma } = await import('../claude/thread');
    await sendToAlma(WORKSHOP_THREAD, message);
    return undefined;
  } catch (e) {
    return e instanceof Error ? e.message : String(e);
  }
}

const tag = (kind: string, attrs: Record<string, string | number>): string =>
  `<harness-action kind="${kind}" ${Object.entries(attrs).map(([k, v]) => `${k}="${String(v).replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;')}"`).join(' ')}/> `;

/** What every ask for a round says: who goes, by which recipe, and the two rules that are Alma's to keep. */
function dispatchWords(m: ModelEntry, recipe: string): string {
  const { id } = m.meta;
  return `Send one background sub-agent described exactly \`${jobOf(m)}\` for round ${m.meta.rounds.length}, as the recipe ${recipe} says (read "Before you dispatch" first; the Modeler reads the rest). The model's library id is ${id}, its folder ${m.dir}. ` +
    'Only one Modeler, or you, uses the open Blender at a time: when one is at work, this one goes out once it is back. Say in one line that it went out, then end your turn. The Workshop page shows the version once it is handed in; approving it is the user\'s own click there, never yours.';
}

/** How a round that is generated begins: its price before anything else. */
const quoteWords = (m: ModelEntry, recipe: string): string =>
  `It starts from a generated model, and every try costs money. Quote it as the recipe ${recipe} says under "A generated start", and send nobody yet. The model's library id is ${m.meta.id}, its folder ${m.dir}. The price shows on the model's page by itself, and only the user's press there is the go: a yes in the thread is none, and never write an answer on the card yourself. Say in one line that the price waits there, then end your turn; the app tells you when they press.`;

/** A new model: `from` is where the file of a refine start came from, in the owner's words. */
export interface NewModel { name: string; idea: string; style: string; height: number; start: Start; from?: string; /** The id of the universe it starts in. */ universe?: string; pending?: { id: string; files: string[] } }

/** Checks a POST body; throws with the first problem. */
export function parseNewModel(b: Record<string, unknown>): NewModel {
  const str = (v: unknown) => (typeof v === 'string' ? v.trim() : '');
  if (b.type !== undefined && b.type !== 'character') throw new WorkshopError('Props cannot be made here yet: the tools hand in characters only. A prop still goes into a film the way it did', 422);
  const start = b.start === undefined ? 'build' : STARTS.find((s) => s === b.start);
  if (!start) throw new WorkshopError(`a model starts by hand, generated or from a file (${STARTS.join(', ')})`);
  const name = str(b.name).replace(/\s+/g, ' ');
  if (!name || name.length > NAME_MAX) throw new WorkshopError(`the name is 1 to ${NAME_MAX} characters`);
  if (!/[\p{L}\p{N}]/u.test(name)) throw new WorkshopError('the name needs letters or digits');
  const idea = typeof b.idea === 'string' ? b.idea.replace(/\r\n/g, '\n').trim() : '';
  if (!idea || idea.length > WORDS_MAX) throw new WorkshopError(`say who the character is, in 1 to ${WORDS_MAX} characters`);
  const height = Number(b.height);
  if (!Number.isFinite(height) || height < HEIGHT_MIN || height > HEIGHT_MAX) throw new WorkshopError(`the height is ${HEIGHT_MIN} to ${HEIGHT_MAX} metres`);
  const files = Array.isArray(b.attachments) ? b.attachments : [];
  if (files.length > 20 || !files.every((f): f is string => typeof f === 'string' && /^[A-Za-z0-9][A-Za-z0-9._-]{0,120}$/.test(f) && !f.includes('..'))) throw new WorkshopError('the attached files are not names the app kept');
  if (files.length && !pendingThread(str(b.pending))) throw new WorkshopError('bad form id for the attached files');
  const from = str(b.from).replace(/\s+/g, ' ');
  if (start === 'refine') {
    if (files.filter(isModelFile).length !== 1) throw new WorkshopError(`attach the one file the model starts from (${MODEL_FILES.join(', ')})`);
    if (!from || from.length > FROM_MAX) throw new WorkshopError(`say where the file is from, in 1 to ${FROM_MAX} characters: its licence decides whether a film may use it`);
  }
  return { name, idea, style: str(b.style), height, start, ...(str(b.universe) ? { universe: str(b.universe) } : {}), ...(start === 'refine' ? { from } : {}), ...(files.length ? { pending: { id: str(b.pending), files: [...new Set(files)] } } : {}) };
}

/** Where a refine start's file is and where the user says it is from, kept in the model as start.json: the form asked for
 *  it, a message can be lost, and model.py base writes the words into the provenance. `file`: source/<name>, so that the
 *  library may move, or the full path where the app kept it when it could not be copied there. */
interface StartFile { file?: string; from: string }
const startFile = (dir: string): string => path.join(dir, 'start.json');
const startText = (s: StartFile): string => `${JSON.stringify(s, null, 1)}\n`;
async function readStart(m: ModelEntry): Promise<StartFile | undefined> {
  const s = await readJson(startFile(m.dir));
  return s && typeof s.from === 'string' ? { from: s.from, ...(typeof s.file === 'string' ? { file: path.resolve(m.dir, s.file) } : {}) } : undefined;
}
/** The file a round begins from, in the message to Alma: every ask for round 1 says it. */
async function startWords(m: ModelEntry): Promise<string> {
  const s = await readStart(m);
  if (!s) return '';
  const inside = !!s.file && path.dirname(s.file) === path.join(m.dir, 'source');
  return `${s.file ? `The file it starts from is ${s.file}, a copy of the user's${inside ? '' : ' (it could not be put into the model\'s source/; give model.py base that path)'}. ` : ''}Where it is from, in their words: “${s.from}”. `;
}

const STARTED: Record<Start, string> = { build: 'built by hand', generate: 'from a generated model', refine: 'from a file of theirs' };

/** Round 1's ask: a generated start is quoted before anyone is sent, a file is made ready before its Modeler goes. */
async function firstWords(m: ModelEntry, recipe: string): Promise<string> {
  const start = m.meta.rounds[0].start;
  if (start === 'generate') return quoteWords(m, recipe);
  return `${start === 'refine' ? 'It starts from a file: make that ready first, as the recipe says under "A start from a file". ' + await startWords(m) + 'Then: ' : ''}${dispatchWords(m, recipe)}`;
}

/** Something has this name, also a link that leads nowhere. */
const taken = (file: string): boolean => { try { lstatSync(/*turbopackIgnore: true*/ file); return true; } catch { return false; } };

/** An id nothing in that folder of the library has: "grumpy-baker", "grumpy-baker-2" …, in plain letters whatever alphabet the
 *  name is in ("Мой пекарь": moy-pekar), and `bare` for one whose letters have none. */
function freeId(name: string, root: string = modelsRoot(), bare = 'model'): string {
  const base = libraryId(latin(name)).slice(0, 100) || bare;
  for (let n = 1; ; n++) {
    const id = n === 1 ? base : `${base}-${n}`;
    if (!taken(path.join(root, id))) return id;
  }
}

/** One run of a studio tool of the library, logged; `refused` makes the words of what it said when it did not do it. */
export async function libraryPy(tool: string, w: Writer, folder: string, args: string[], refused: (said: string) => string): Promise<void> {
  const r = await runTool('perl', ['-e', 'alarm 60; exec @ARGV', pythonBin(), path.join(studioDir(), 'tools', 'blender', tool), ...args], studioDir());
  const said = [r.stdout.trim(), r.stderr.trim()].filter(Boolean).join('\n').slice(0, 2000);
  const ok = r.code === 0 && !r.signal;
  await w.ran(`tools/blender/${tool} ${args.slice(0, 2).join(' ')}`, w.show(folder), ok ? undefined : `failed: ${said.split('\n').pop()}`);
  if (!ok) throw new WorkshopError(r.signal === 'SIGALRM' ? `${tool} did not finish within a minute` : refused(said || `${tool} ended with ${r.code}`), 422);
}
const modelPy = (w: Writer, folder: string, args: string[]): Promise<void> => libraryPy('model.py', w, folder, args, (said) => `The model was not made. ${said}`);
/** A tool's own words, as a sentence: "refused: Moon Radio has that name already" is "Moon Radio has that name already".
 *  What it says when it breaks is for the log, not for the owner. */
export const toolWords = (what: string) => (said: string): string => (said.includes('Traceback (most recent call last)') ? `It was not saved: the studio’s tool for ${what} stopped with an error. Ask Alma to run it.` : said).replace(/^refused: /gm, '').replace(/^\p{Ll}/u, (c) => c.toUpperCase());
const universePy = (w: Writer, id: string, args: string[]): Promise<void> => libraryPy('universe.py', w, path.join(universesRoot(), id), args, toolWords('universes'));

async function ready(recipe: string): Promise<void> {
  if (!(await libraryReachable())) throw new LibraryUnavailable();
  const blocked = blockedWhy(recipe);
  if (blocked) throw new WorkshopError(blocked, 409);
}

export async function newModel(input: NewModel, recipe: string = MODEL_RECIPE): Promise<Done> {
  await ready(recipe);
  const style = (await modelStyles()).find((s) => s.id === input.style);
  if (!style) throw new WorkshopError('choose a style');
  const universe = input.universe ? (await readUniverses()).universes.find((u) => u.id === input.universe) : undefined;
  if (input.universe && !universe) throw new WorkshopError('The universe it should go into is not there any more. Nothing was made: look again', 409);
  // the page warned of it and the owner went on: said to Alma, so that nobody asks them again
  const chose = heightWarning(input.height, input.start === 'build' ? style.heights : style.received, input.start) ? 'That height is outside the ones such characters pass their checks at: the page said so and the user chose it all the same, so put that in the brief and do not ask again. ' : '';
  const gone = input.pending ? await missingPending(input.pending.id, input.pending.files) : [];
  const cannot = input.start === 'generate' ? generateStart().why : undefined;
  if (cannot) throw new WorkshopError(`A generated model cannot be made now. ${cannot}`, 409);
  if (gone.length) throw new WorkshopError(`Attached files are no longer kept (a form waits a day): ${gone.join(', ')}. Remove them and attach them again`, 409);
  const id = freeId(input.name);
  const folder = path.join(modelsRoot(), id);
  const w = writer(`new model ${id}`);
  await modelPy(w, folder, ['new', id, `--name=${input.name}`, '--type', 'character', '--style', input.style, `--asked=${input.idea}`, '--start', input.start, '--by', 'owner']);
  try {
    await modelPy(w, folder, ['bench', id, '--height', String(input.height)]);
    if (input.from) await w.writeNew(startFile(folder), startText({ from: input.from }));
  } catch (e) {
    // a model without its bench cannot be worked on: what this press made a moment ago goes again, so it can be pressed again
    await fs.rm(folder, { recursive: true, force: true });
    throw e;
  }
  const refs = input.pending ? await adoptPending(input.pending.id, input.pending.files, path.join(folder, 'source'), w) : undefined;
  const base = input.start === 'refine' ? refs?.moved.find((f) => isModelFile(f.to)) : undefined;
  if (input.from) {
    const file = base ? path.relative(folder, base.to) : refs?.failed.find((f) => isModelFile(f.file))?.at;
    await w.replaceWhole(startFile(folder), startText({ from: input.from }), startText({ ...(file ? { file } : {}), from: input.from }));
  }
  // the model stands without it: one that could not be put in is in none, with a line in the log
  const belongs = !!universe && await universePy(w, universe.id, ['set', universe.id, `--in=${id}`]).then(() => true, () => false);
  const m = (await getModel(id))!;
  const others = refs?.moved.filter((f) => f !== base) ?? [];
  const pictures = [
    others.length ? `The user attached reference pictures or files, in the model's source/: ${others.map((f) => f.to).join(', ')}. ${input.start === 'generate' && others.some((f) => isPicture(f.to)) ? 'Generate it from the picture, not from the words, when that shows the whole character as the recipe asks. ' : 'Give the Modeler their paths. '}` : '',
    refs?.failed.length ? `These could not be copied there and are still where the app kept them: ${refs.failed.map((f) => f.at || f.file).join(', ')}. ` : '',
  ].join('');
  const untold = await tell(tag('new-model', { model: id, name: input.name }) + defuse(
    `The user started a new model on the Workshop page: ${input.name}, a character ${input.height} m tall in the style ${input.style}, ${STARTED[input.start]}. The app made the model and its bench. ${belongs ? `It belongs to the universe ${universe!.name}. ` : ''}${chose}${await firstWords(m, recipe)} ${pictures}The idea, in the user's words:\n\n${input.idea}`));
  return { view: await viewOf(m), ...(untold ? { untold } : {}) };
}

/** A round goes on only for a model that is not discarded. */
const kept = (m: ModelEntry): ModelEntry => {
  if (isDiscarded(m.meta)) throw new ModelRefused(`${m.meta.id} is discarded; bring it back first`);
  return m;
};

const found = async (id: string): Promise<ModelEntry> => {
  const m = await getModel(id);
  if (m) return m;
  if (!(await libraryReachable())) throw new LibraryUnavailable();
  throw new ModelRefused(`no such model: ${id}`, 404);
};

/** `v`: the version the notes were written on. `more`: the owner said yes to another round past the cap. */
export async function sendNotes(id: string, text: string, v: unknown, more: boolean, recipe: string = MODEL_RECIPE): Promise<Done> {
  await ready(recipe);
  const before = kept(await found(id));
  const n = before.meta.rounds.length;
  const about = before.lockedThrough;
  if (before.status !== 'draft' && v !== about) throw new WorkshopError(`Not sent: these notes are on v${String(v)}, and v${about} was handed in meanwhile. Look at v${about} first; your words are kept`, 409);
  if (capped(before) && !more) throw new WorkshopError(`Not sent: ${n} rounds are made, and another one needs your yes. Press “One more round” first; your words are kept`, 409);
  const m = await addNotes(id, text, writer(`notes ${id}`));
  const untold = await tell(tag('model-notes', { model: id, name: m.meta.name, v: about, round: n + 1 }) + defuse(
    `The user gave notes on v${about} of the model ${m.meta.name} on the Workshop page, which opens round ${n + 1} (v${m.lockedThrough + 1}). ${dispatchWords(m, recipe)} The notes, in the user's words:\n\n${text.trim()}`));
  return { view: await viewOf(m), ...(untold ? { untold } : {}) };
}

export async function askAgain(id: string, recipe: string = MODEL_RECIPE): Promise<Done> {
  await ready(recipe);
  const m = kept(await found(id));
  if (m.status !== 'draft') throw new ModelRefused(`v${m.lockedThrough} is handed in; there is no round to go on with`);
  const waits = (await modelJobs(m)).prices.find((j) => j.kind === 'model' || j.kind === 'rig');
  if (waits) throw new ModelRefused(`It waits for your yes or no: the price of its ${waits.kind === 'rig' ? 'bones' : 'model'} is at the top of this page, and nothing goes on before you press`);
  const round = m.meta.rounds[m.meta.rounds.length - 1];
  const words = round.n > 1 ? dispatchWords(m, recipe)
    : round.start === 'generate' ? `See first how far it came: a quote with the go and no file yet is run (running it again never pays twice); with the file there, the Modeler goes: ${dispatchWords(m, recipe)} With neither, it begins at its price. ${quoteWords(m, recipe)}` : await firstWords(m, recipe);
  const untold = await tell(tag('model-again', { model: id, name: m.meta.name, round: round.n }) + defuse(
    `The user asks you to go on with round ${round.n} of the model ${m.meta.name}: no Modeler is at work on it and v${m.lockedThrough + 1} is not handed in. When its last report named something the user has to do or decide (a Blender file to save, a check it could not pass), say that first and send nobody until it is settled. Else: ${words} What the round asks, in ${round.by === 'owner' ? "the user's words" : 'your own words'}:\n\n${round.asked}`));
  return { view: await viewOf(m), ...(untold ? { untold } : {}) };
}

type Told = Pick<PaidJob, 'quote' | 'kind' | 'service'> & { eur?: number; usd?: number };
const whatJob = (m: ModelEntry, job: Told): string => `the paid job ${job.quote} of the model ${m.meta.name} (${job.service}, €${job.eur}, about $${job.usd})`;
/** The message of a yes: the one command it is for, and what comes after. */
async function goWords(m: ModelEntry, job: Told, recipe: string): Promise<string> {
  const next = job.kind.startsWith('voice') ? 'The voices show on the model\'s page as they land, where the user hears them and chooses; say in one line that they are there, then end your turn.' : job.kind !== 'model' ? 'Then go on with what it was for.' : `Once its file is there: ${dispatchWords(m, recipe)}`;
  return tag('model-go', { model: m.meta.id, name: m.meta.name, quote: job.quote }) + defuse(
    `The user gave the go for ${whatJob(m, job)} on the Workshop page. The app wrote it on the card. Run it now, from the studio folder: \`${await runWords(m, job)}\`. The go is for this one quote; anything else that costs money is quoted again. ${next}`);
}

/** The message of a yes once more, for a job that was answered and not made yet: Alma may never have got the first one.
 *  It pays for nothing twice, as the tool sends each request once. */
export async function tellAgain(id: string, card: unknown, recipe: string = MODEL_RECIPE): Promise<Done> {
  const m = kept(await found(id));
  const job = (await modelJobs(m)).answered.find((j) => j.card === card && (j.state === 'given' || j.state === 'making'));
  if (!job) throw new ModelRefused('That job is not waiting to be made any more: look again');
  const untold = await tell(await goWords(m, job, recipe));
  return { view: await viewOf(m), ...(untold ? { untold } : {}) };
}

/** The press on a paid job's price: `yes` lets that one job run, anything else closes it. `sum`: over all that was
 *  quoted, as the page showed it. Written into the log before it is written on the card, as an approval is; what runs is the tool's own check
 *  of the card. */
export async function answerPaid(id: string, card: unknown, sum: unknown, yes: boolean, headers: Headers, recipe: string = MODEL_RECIPE): Promise<Done> {
  const m = kept(await found(id));
  const job = await askedJob(m, card, sum, yes);
  const price = `€${job.eur}, about $${job.usd}`;
  const line = { model: path.basename(m.dir), v: null, what: 'job' as const, quote: job.quote, sum: job.sum, yes, why: `${job.service}, ${price}`, origin: originOf(headers) };
  try {
    await logApproval({ ...line, decision: 'clicked' });
  } catch (e) {
    throw new WorkshopError(`Nothing was paid: the press could not be written into the log (${e instanceof Error ? e.message : String(e)})`, 500);
  }
  try {
    await answerJob(m, job, yes, writer(`${yes ? 'go' : 'not now'} ${id}`));
  } catch (e) {
    await logApproval({ ...line, decision: 'not made', why: `${e instanceof Error ? e.message : String(e)}` }).catch(() => undefined);
    throw e;
  }
  const untold = await tell(yes ? await goWords(m, job, recipe) : tag('model-no-go', { model: id, name: m.meta.name, quote: job.quote }) + defuse(
    `The user said no to ${whatJob(m, job)} on the Workshop page. It is closed, and nothing was paid. Do not quote it again by yourself: ask them in the thread what they want instead${job.kind === 'model' ? ' (other words, a picture, or built by hand, which costs nothing)' : ''}.`));
  return { view: await viewOf(m), ...(untold ? { untold } : {}) };
}

/** The press of Approve, already told apart from a call that is no click (the route): logged, then made. `shown`: the sum
 *  of the version's files as the page showed them (WorkshopVersion.files); the owner says yes to those and to no others. */
export async function approve(id: string, v: unknown, shown: unknown, headers: Headers): Promise<Done> {
  const m = await getModel(id);
  const files = m && typeof v === 'number' ? handedInAs(m, v) : undefined;
  const line = { model: id, v: typeof v === 'number' ? v : null, ...(files ? { files } : {}), origin: originOf(headers) };
  // the approved version again, without the owner's last press behind it: that press is what was missing, and meta.json
  // stays as it is
  const again = !!m && m.approved !== null && m.approved === v && behindOf(m, await clicks()) !== 'yes';
  try {
    await logApproval({ ...line, decision: 'clicked' });
  } catch (e) {
    throw new WorkshopError(`Not approved: the click could not be written into the approvals log (${e instanceof Error ? e.message : String(e)})`, 500);
  }
  try {
    if (files !== undefined && shown !== files) throw new ModelRefused(`Not approved: v${String(v)} changed since this page loaded it: look again`);
    if (again && !madeForYou(m.meta)) {
      const why = await notAsHandedIn(kept(m), m.approved!);
      if (why) throw new ModelRefused(`v${m.approved} was not approved: ${why}. Ask for a new version instead`);
      return { view: await viewOf(m) };
    }
    return { view: await viewOf(await approveModel(id, v as number, writer(`approve ${id}`))) };
  } catch (e) {
    await logApproval({ ...line, decision: 'not made', why: e instanceof Error ? e.message : String(e) }).catch(() => undefined);
    throw e;
  }
}

/** The press of "Take it back" on an approval their assistant made for them: logged, then made. */
export async function takenBack(id: string, v: unknown, headers: Headers): Promise<Done> {
  const line = { model: id, v: typeof v === 'number' ? v : null, what: 'back' as const, origin: originOf(headers) };
  try {
    await logApproval({ ...line, decision: 'clicked' });
  } catch (e) {
    throw new WorkshopError(`Not taken back: the click could not be written into the approvals log (${e instanceof Error ? e.message : String(e)})`, 500);
  }
  try {
    return { view: await viewOf(await takeBack(id, v as number, writer(`take back ${id}`))) };
  } catch (e) {
    await logApproval({ ...line, decision: 'not made', why: e instanceof Error ? e.message : String(e) }).catch(() => undefined);
    throw e;
  }
}

/** The switch "Let my assistant approve for me", as the owner clicked it. */
export async function switchAssistant(on: unknown, called: unknown, headers: Headers): Promise<Assistant> {
  const name = on === true ? assistantName(called) : (await assistantNow()).name;
  if (name === undefined) throw new WorkshopError(`Say what your assistant is called, in 1 to ${ASSISTANT_NAME_MAX} characters`);
  try {
    return await setAssistant(on === true, name, headers);
  } catch (e) {
    throw new WorkshopError(`Not changed: the switch could not be written down (${e instanceof Error ? e.message : String(e)})`, 500);
  }
}

/** Alma is asked to quote voices for the owner to choose from; what they should sound like is theirs to say, or not. */
export async function askVoices(id: string, text: string): Promise<Done> {
  if (!(await libraryReachable())) throw new LibraryUnavailable();
  const m = kept(await found(id));
  if (m.meta.type !== 'character') throw new ModelRefused('a prop has no voice');
  const words = text.trim();
  if (words.length > WORDS_MAX) throw new WorkshopError(`say it in at most ${WORDS_MAX} characters`);
  const blocked = await noRound(m);
  if (blocked) throw new WorkshopError(blocked, 409);
  const jobs = await modelJobs(m);
  const voices = (j: { kind: string }) => j.kind.startsWith('voice');
  if (jobs.prices.some(voices)) throw new WorkshopError('Voices are priced already, and wait for your yes or your no, at the top of the page', 409);
  if (jobs.answered.some(voicesComing)) throw new WorkshopError('Voices are being made already', 409);
  const round = await nextRound(m);
  const bench = path.join(m.dir, 'bench');
  const untold = await tell(tag('model-voices', { model: id, name: m.meta.name, round }) + defuse(
    `The user asks for voices to choose from for the model ${m.meta.name} on the Workshop page: round ${round}. Choose up to 6 presets that fit (\`tools/voices/fal_tts.py voices\` lists them) and quote them in its bench, from the studio folder: ` +
    `\`FILM="${bench}" .venv/bin/python tools/voices/fal_tts.py preview quote C01 --round ${round} --voice <endpoint>#<voice> …\`. A quote is free. Its card, with the price, shows on the model's page, and only the user's press there pays for it: run nothing now, write no answer yourself, say in one line what you quoted and why, then end your turn. ` +
    `Choosing the default voice is the user's own click on that page too, never yours. The recipe show.md, "A character's voice", has the rest.\n\nWho the character is, in the user's words:\n\n${m.meta.rounds[0].asked}${words ? `\n\nWhat it should sound like, in the user's words:\n\n${words}` : ''}`));
  if (untold === undefined) await keepOnPage(m, { asked: { round, at: new Date().toISOString() } }, writer(`voices ${id}`));
  return { view: await viewOf(m), ...(untold ? { untold } : {}) };
}

/** The owner went to hear a round: with a default in use, it is not said to wait any more. */
export async function heardVoices(id: string, round: unknown): Promise<Done> {
  const m = kept(await found(id));
  if (typeof round !== 'string' || (await voiceView(m, await voiceClicks())).ready?.round !== round) return { view: await viewOf(m) };
  await keepOnPage(m, { heard: round }, writer(`voices heard ${id}`));
  return { view: await viewOf(m) };
}

/** pick.py on the bench's option, so that its tools speak in the voice chosen (voices/cast.json). It calls no service. */
async function pickInBench(m: ModelEntry, option: number, w: Writer): Promise<void> {
  const bench = path.join(m.dir, 'bench');
  const r = await runTool('perl', ['-e', 'alarm 60; exec @ARGV', pythonBin(), path.join(studioDir(), 'tools', 'voices', 'pick.py'), '--film', bench, 'C01', String(option), '--note', `The user, ${new Date().toISOString().slice(0, 10)}, chose it on the Workshop page`], studioDir());
  const ok = r.code === 0 && !r.signal;
  const said = (r.stderr.trim() || r.stdout.trim()).split('\n').at(-1) ?? '';
  await w.ran(`tools/voices/pick.py C01 ${option}`, w.show(bench), ok ? undefined : `failed: ${said}`);
  if (!ok) throw new WorkshopError(`The voice was not chosen: ${said || 'pick.py did not finish'}`, 422);
}

/** One press of "Use this voice" at a time for a model: the second of two finds what the first one made. */
const g = globalThis as unknown as { __voicePresses?: Map<string, Promise<unknown>> };
const presses = (g.__voicePresses ??= new Map());
export async function chooseVoice(id: string, key: unknown, shown: unknown, headers: Headers): Promise<Done> {
  const before = presses.get(id);
  const mine = (async () => { await before?.catch(() => undefined); return choose(id, key, shown, headers); })();
  presses.set(id, mine);
  try {
    return await mine;
  } finally {
    if (presses.get(id) === mine) presses.delete(id);
  }
}

/** The press of "Use this voice": `key` names it (voice.ts VoiceOption), `shown` is its sum as the page played it. Logged
 *  before it is made, as an approval is. The voice the model has already, without that click behind it, is only logged. */
async function choose(id: string, key: unknown, shown: unknown, headers: Headers): Promise<Done> {
  const m = kept(await found(id));
  const chosen = typeof key === 'string' && m.meta.type === 'character' ? await voiceChosen(m, key) : undefined;
  const line = { model: id, v: null, what: 'voice' as const, ...(chosen?.of ? { voice: chosen.of } : {}), origin: originOf(headers) };
  const now = await voiceNow(m, await voiceClicks());
  try {
    await logApproval({ ...line, decision: 'clicked' });
  } catch (e) {
    throw new WorkshopError(`Not chosen: the click could not be written into the approvals log (${e instanceof Error ? e.message : String(e)})`, 500);
  }
  try {
    if (!chosen) throw new ModelRefused(m.meta.type === 'character' ? 'There is no such voice any more: look again' : 'a prop has no voice');
    if (chosen.refused) throw new ModelRefused(`It cannot be the default voice. ${chosen.refused}`);
    if (!chosen.of || shown !== chosen.of) throw new ModelRefused('Not chosen: this voice changed since the page loaded it. Listen again');
    if (now?.of === chosen.of) {
      if (now.use) throw new ModelRefused('It is the default voice already');
      return { view: await viewOf(m) };
    }
    if (!chosen.next) throw new ModelRefused('There is no such voice any more: look again');
    const w = writer(`voice ${id}`);
    if (chosen.option !== undefined) await pickInBench(m, chosen.option, w);
    const chose = await setVoice(id, chosen.next, w);
    // a voice of the library or from before is no option of the bench: it goes in as a cast character's does. The choice is
    // made by then, so a bench that cannot take it is a line in the log and no refusal
    if (chosen.option === undefined && await ownFile(m.dir, 'bench/voices/spec.py')) await giveVoice({ dir: path.join(m.dir, 'bench'), cid: 'C01', slug: id, name: m.meta.name }, chose, w).catch((e: unknown) => w.ran('the default voice into the bench', w.show(m.dir), `failed: ${e instanceof Error ? e.message : String(e)}`));
    return { view: await viewOf(chose) };
  } catch (e) {
    await logApproval({ ...line, decision: 'not made', why: e instanceof Error ? e.message : String(e) }).catch(() => undefined);
    throw e;
  }
}

export async function discard(id: string, on: boolean): Promise<Done> {
  const m = await discardModel(id, on, writer(`${on ? 'discard' : 'bring back'} ${id}`));
  const untold = on && m.status === 'draft'
    ? await tell(tag('model-discarded', { model: id, name: m.meta.name }) + defuse(`The user discarded the model ${m.meta.name} (${id}) on the Workshop page while round ${m.meta.rounds.length} was open. Stop its Modeler if one is at work, and send no other. Its files stay where they are; delete nothing.`))
    : undefined;
  return { view: await viewOf(m), ...(untold ? { untold } : {}) };
}

export async function remove(id: string): Promise<void> {
  const its = universesWith(id, (await readUniverses()).universes);
  const w = writer(`delete ${id}`);
  await deleteModel(id, w);
  // it is gone by now: a universe that still names it is a line in the log, and skips it
  for (const u of its) await universePy(w, u.id, ['set', u.id, `--out=${id}`]).catch(() => undefined);
}

/** The fields of a universe's form that were sent, checked: `style` null is "not yet". */
function universeFields(b: Record<string, unknown>): { name?: string; style?: string | null; ids: (key: string) => string[] } {
  const name = b.name === undefined ? undefined : typeof b.name === 'string' ? projectName(b.name) : '';
  if (name !== undefined && (!name || [...name].length > UNIVERSE_NAME_MAX)) throw new WorkshopError(name ? `The name is longer than ${UNIVERSE_NAME_MAX} characters` : 'It needs a name');
  if (b.style !== undefined && b.style !== null && !(typeof b.style === 'string' && LIBRARY_ID.test(b.style))) throw new WorkshopError('choose a style, or none yet');
  const ids = (key: string): string[] => {
    const v = b[key] ?? [];
    if (!Array.isArray(v) || v.length > 1000 || !v.every((x): x is string => typeof x === 'string' && LIBRARY_ID.test(x))) throw new WorkshopError(`${key} is a list of models`);
    return v;
  };
  return { ...(name !== undefined ? { name } : {}), ...(b.style !== undefined ? { style: b.style as string | null } : {}), ids };
}

const universeNow = async (id: string): Promise<{ universe: Universe }> => {
  const universe = (await readUniverses()).universes.find((u) => u.id === id);
  if (!universe) throw new WorkshopError('It is not there any more: look again', 404);
  return { universe };
};

/** New universe: {name, style?, characters?}. Its id is made from its name, as a model's is. */
export async function newUniverse(b: Record<string, unknown>): Promise<{ universe: Universe }> {
  const { name, style, ids } = universeFields({ name: '', ...b });
  const characters = ids('characters');
  if (!(await libraryReachable())) throw new LibraryUnavailable();
  const id = freeId(name!, universesRoot(), 'universe');
  await universePy(writer(`new universe ${id}`), id, ['new', id, `--name=${name}`, ...(style ? [`--style=${style}`] : []), ...characters.map((x) => `--in=${x}`)]);
  return universeNow(id);
}

/** {voice: {of: a character or narrator, voice: own | <voice> | null, how?}}, as universe.py voice takes it. Whom and what there is, it knows. */
function voiceArgs(id: string, raw: unknown): string[] {
  const { of, voice, how } = asRecord(raw) ?? {};
  const named = (x: unknown): x is string => typeof x === 'string' && LIBRARY_ID.test(x);
  if (!named(of) || !(voice === null || named(voice)) || !(how === undefined || (isHow(how) && voice !== null))) throw new WorkshopError('That choice does not read');
  return ['voice', id, of, voice ?? 'none', ...(how ? [`--how=${how}`] : [])];
}

/** Change: {name?, style?, in?, out?}, only what is to be another than it was; or one voice (voiceArgs). */
export async function changeUniverse(id: string, b: Record<string, unknown>): Promise<{ universe: Universe }> {
  const { name, style, ids } = universeFields(b);
  if (b.voice !== undefined && Object.keys(b).length > 1) throw new WorkshopError('A voice is changed by itself, with nothing else');
  const args = b.voice !== undefined ? voiceArgs(id, b.voice) : ['set', id, ...(name !== undefined ? [`--name=${name}`] : []), ...(style !== undefined ? [`--style=${style ?? 'none'}`] : []), ...ids('in').map((x) => `--in=${x}`), ...ids('out').map((x) => `--out=${x}`)];
  if (args.length < 3) throw new WorkshopError('Nothing to change was sent');
  if (!(await libraryReachable())) throw new LibraryUnavailable();
  if (!LIBRARY_ID.test(id) || !taken(path.join(universesRoot(), id))) throw new WorkshopError('There is no such universe', 404);
  await universePy(writer(`change universe ${id}`), id, args);
  return universeNow(id);
}
