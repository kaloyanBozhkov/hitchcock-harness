// What the owner recorded on a film's record page and what became of it, all in <film>/voices/record/:
//   page.json           the app's own, and the only file here that is written over: `rev`, who speaks (My voice or AI voice), and for each line the
//                       recording that counts, with the words it was spoken for
//   submitted-<n>.json  one press of Send (send.ts), never changed
//   filed-<n>.json      what became of each line of it (the studio's record_page.py file writes it, after each line)
// The recordings are in <film>/audio/own/, V05-page-1.m4a and on, as they came: none is ever changed, written over or deleted.
// Where a line stands is worked out from these files each time, so it is the same after a reload, in another tab and after
// the app stopped halfway. A change says which `rev` it saw; one that saw an older page is refused, and that page looks again.
import { promises as fs } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { personOf } from '@/lib/person';
import { asNumber, asRecord, asString, exists, readText } from '../films/util';
import type { FilmTarget } from '../actions/film';
import { Writer } from '../actions/writes';
import { uploadPath } from '../uploads';
import { filmNow, isOld, openList, RecordRefused, type GoesOn, type List, type ListLine } from './sheet';
import { soundOf } from './sound';

export type Voice = 'own' | 'ai';
/** todo: to record (`was`: the words it was recorded for, when they changed) · recorded: here, not sent · sent: being put in · in: in the film ·
 *  words, nothing: not used, said otherwise or not heard · failed: the Mac could not put it in · cut: the app stopped before its turn. */
export type Step = 'todo' | 'recorded' | 'sent' | 'in' | 'words' | 'nothing' | 'failed' | 'cut';
/** The steps from which a line goes with the next Send. */
export const SENDABLE: readonly Step[] = ['recorded', 'failed', 'cut'];

export interface RecordLine extends Omit<ListLine, 'fold'> { step: Step; was?: string; heard?: string; /** An earlier recording of these words is in the film, and stays there. */ kept?: true; recording?: { path: string; seconds: number } }
export interface RecordCharacter { id: string; name: string; language?: string; /** The owner speaks them. */ own?: true; picture?: string; /** They were to be the owner's, are to have an AI voice now, and nobody was told yet. */ untold?: true }
export interface RecordScene { id: string; /** "S2.1", as every page of the film names it. */ label: string; title: string; happens: string; people: string[]; /** The place's picked background. */ picture?: string; lines: RecordLine[] }
export interface RecordSheet { characters: RecordCharacter[]; scenes: RecordScene[]; /** script.md or voices/spec.py is not the one the list was made from. */ changed?: true; /** What was sent is being put in now. */ filing?: true; /** Alma did not hear of the last lines. */ unheard?: true }
/** `sheet`: null while there is no list yet. */
export interface RecordView { film: { slug: string; title: string }; rev: number; sheet: RecordSheet | null }

interface Take { file: string; words: string; fold: string; seconds: number; at: string; /** The upload it came from, so that the same one asked for twice is taken once. */ upload: string }
/** `voices`: by person (C01, never a look of theirs). */
interface PageFile { version: 1; rev: number; /** The last submission that was told to whoever goes on (send.ts); nothing before it is told again. */ told?: number; voices: Record<string, Voice>; lines: Record<string, Take> }
export interface Submission { version: 1; submission: number; at: string; goes_on: GoesOn; sums: Record<string, string>; /** The people the owner wants an AI voice for (C01). */ ai: string[]; lines: { line: string; character: string; recording: string; words: string }[] }
/** A line's result as record_page.py writes it (its docstring has the fields). */
export interface Filed { line: string; state: string; heard?: string; script?: string; why?: string }
export interface Sent extends Submission { filed: Filed[]; finished: boolean; missing: string[]; /** Lines that are only a sound, and still to be made. */ sounds: string[]; running: boolean }

export const DIR = 'voices/record';
const OWN = 'audio/own';
/** Submissions this server is filing now, by film; on globalThis, since every route bundle that loads this module has to see
 *  the same. `telling`: films whose Alma is being told; `unheard`: those where that did not work the last time. */
const G = globalThis as unknown as { __hhRecord?: { jobs: Map<string, number>; turns: Map<string, Promise<unknown>>; telling: Set<string>; unheard: Set<string> } };
export const now = (G.__hhRecord ??= { jobs: new Map(), turns: new Map(), telling: new Set(), unheard: new Set() });

/** One change of a film's page at a time. */
export function inTurn<T>(slug: string, run: () => Promise<T>): Promise<T> {
  const mine = (now.turns.get(slug) ?? Promise.resolve()).catch(() => undefined).then(run);
  now.turns.set(slug, mine);
  void mine.catch(() => undefined).finally(() => { if (now.turns.get(slug) === mine) now.turns.delete(slug); });
  return mine;
}

const pageFile = (film: FilmTarget): string => path.join(film.dir, DIR, 'page.json');

async function readPage(film: FilmTarget): Promise<{ page: PageFile; text?: string }> {
  const text = await readText(pageFile(film));
  if (text === undefined) return { page: { version: 1, rev: 0, voices: {}, lines: {} } };
  try {
    const p = JSON.parse(text) as PageFile;
    if (p.version === 1 && Number.isInteger(p.rev) && asRecord(p.voices) && asRecord(p.lines)) return { page: p, text };
  } catch { /* said below */ }
  throw new RecordRefused('What you recorded can’t be shown: the page’s own file is broken. What it saved before is safe on your Mac. Tell Alma, or whoever gave you the link.', 422);
}

async function savePage(film: FilmTarget, text: string | undefined, page: PageFile, note: string): Promise<void> {
  const w = new Writer('record page', film.show);
  const next = `${JSON.stringify(page, null, 1)}\n`;
  if (text === undefined) await w.writeNew(pageFile(film), next, note);
  else await w.replaceWhole(pageFile(film), text, next, note);
}

/** No filing takes this long: a process of that number is another one by now. */
const LONGEST_MS = 3 * 60 * 60 * 1000;
/** How long ago something began on this Mac; for ever, when that was before it was last started. */
const sinceStart = (at: string | undefined): number => { const ms = Date.now() - Date.parse(at ?? ''); return ms < os.uptime() * 1000 ? ms : Infinity; };
const alive = (pid: number): boolean => { try { process.kill(pid, 0); return true; } catch (e) { return (e as NodeJS.ErrnoException).code === 'EPERM'; } };
const json = async (file: string): Promise<Record<string, unknown> | undefined> => { try { return asRecord(JSON.parse((await readText(file)) ?? '')); } catch { return undefined; } };

/** Every press of Send so far, the last one last. */
export async function submissions(film: FilmTarget): Promise<Sent[]> {
  const dir = path.join(film.dir, DIR);
  const ns = (await fs.readdir(dir).catch(() => [] as string[])).flatMap((f) => { const m = /^submitted-(\d+)\.json$/.exec(f); return m ? [Number(m[1])] : []; }).sort((a, b) => a - b);
  return Promise.all(ns.map(async (n): Promise<Sent> => {
    const [sub, filed] = await Promise.all([json(path.join(dir, `submitted-${n}.json`)), json(path.join(dir, `filed-${n}.json`))]);
    const finished = asString(filed?.finished) !== undefined;
    const pid = asNumber(filed?.pid);
    return {
      version: 1, submission: n, at: asString(sub?.at) ?? '', goes_on: sub?.goes_on === 'director' ? 'director' : 'alma', sums: (asRecord(sub?.sums) ?? {}) as Record<string, string>,
      ai: (Array.isArray(sub?.ai) ? sub.ai : []) as string[], lines: (Array.isArray(sub?.lines) ? sub.lines : []) as Submission['lines'],
      filed: (Array.isArray(filed?.lines) ? filed.lines : []) as Filed[], finished, missing: (Array.isArray(filed?.missing) ? filed.missing : []) as string[], sounds: (Array.isArray(filed?.sounds) ? filed.sounds : []) as string[],
      // the app may have stopped and started again while the studio's tool went on
      running: !finished && (now.jobs.get(film.slug) === n || (pid !== undefined && sinceStart(asString(filed?.started)) < LONGEST_MS && alive(pid))),
    };
  }));
}

const RESULT: Record<string, Step> = { in: 'in', words: 'words', nothing: 'nothing' };
function stands(line: ListLine, take: Take | undefined, sent: Sent[]): Pick<RecordLine, 'step' | 'was' | 'heard' | 'kept'> {
  if (!take) return { step: 'todo' };
  if (take.fold !== line.fold && take.words !== line.words) return { step: 'todo', was: take.words };
  const last = sent.findLast((s) => s.lines.some((l) => l.line === line.id && l.recording === take.file));
  if (!last) return { step: 'recorded' };
  const got = last.filed.find((f) => f.line === line.id);
  if (!got) return { step: last.running ? 'sent' : 'cut' };
  const kept = got.state !== 'in' && sent.some((s) => s.lines.some((l) => l.line === line.id && l.words === line.words) && s.filed.some((f) => f.line === line.id && f.state === 'in'));
  return { step: RESULT[got.state] ?? 'failed', ...(kept ? { kept: true as const } : {}), ...(got.state === 'words' && asString(got.heard) ? { heard: got.heard } : {}) };
}

/** Everything a change needs to know, read once in its turn. */
export async function readRecord(slug: string) {
  const { film, list } = await openList(slug);
  const [{ page, text }, sent] = await Promise.all([readPage(film), submissions(film)]);
  return { film, list, page, sent, save: (next: PageFile, note: string) => savePage(film, text, next, note) };
}
type Read = Awaited<ReturnType<typeof readRecord>>;

async function sheetOf(film: FilmTarget, list: List, { page, sent }: Read): Promise<RecordSheet> {
  const [has, old] = await Promise.all([filmNow(film, list), isOld(film, list)]);
  const told = new Set(sent.at(-1)?.ai);
  return {
    characters: list.characters.map(({ own, ...c }) => {
      const theirs = own || has.own(c.id);
      const voice = page.voices[personOf(c.id)] ?? (theirs ? 'own' : 'ai');
      const picture = has.face(c.id);
      return { ...c, ...(voice === 'own' ? { own: true as const } : theirs && !told.has(personOf(c.id)) ? { untold: true as const } : {}), ...(picture ? { picture } : {}) };
    }),
    scenes: list.scenes.map((s) => {
      const picture = has.background(s.id);
      return {
        id: s.id, label: has.label(s.id), title: s.title, happens: s.happens, people: s.people, ...(picture ? { picture } : {}),
        lines: s.lines.map(({ fold, ...l }): RecordLine => {
          const take = page.lines[l.id];
          const at = stands({ ...l, fold }, take, sent);
          return { ...l, ...at, ...(take && !at.was ? { recording: { path: film.show(path.join(film.dir, take.file)), seconds: take.seconds } } : {}) };
        }),
      };
    }),
    ...(old ? { changed: true as const } : {}), ...(sent.some((s) => s.running) ? { filing: true as const } : {}), ...(now.unheard.has(film.slug) ? { unheard: true as const } : {}),
  };
}

export async function recordView(slug: string): Promise<RecordView> {
  const r = await readRecord(slug);
  return { film: { slug, title: r.film.title }, rev: r.page.rev, sheet: r.list ? await sheetOf(r.film, r.list, r) : null };
}

/** What every change starts with: a list, and a page that saw the state as it is. */
export async function readFor(slug: string, rev: unknown): Promise<Read & { list: List }> {
  const r = await readRecord(slug);
  if (!r.list) throw new RecordRefused('There is no list of lines yet.', 409);
  if (rev !== r.page.rev) throw new RecordRefused('This page changed in another tab. Look again.', 409, true);
  return { ...r, list: r.list };
}

/** A free name for a line's recording: no two of a line share a number, whatever their endings, since own_voice.py keeps
 *  each one's words beside it as <name>.stt.json. */
async function nextTake(film: FilmTarget, line: string): Promise<string> {
  const names = await fs.readdir(path.join(film.dir, OWN)).catch(() => [] as string[]);
  const taken = names.map((f) => Number(new RegExp(`^${line}-page-(\\d+)\\.`, 'i').exec(f)?.[1] ?? 0));
  return `${OWN}/${line}-page-${Math.max(0, ...taken) + 1}`;
}

/** A recording the page has sent up (the upload route's name for it) becomes the line's: copied into the film as it is, under
 *  a name made here. The one before it stays where it is. */
export function keepTake(slug: string, input: { line?: unknown; file?: unknown; rev?: unknown }): Promise<RecordView> {
  return inTurn(slug, async () => {
    const src = typeof input.file === 'string' ? uploadPath(slug, input.file) : undefined;
    // the page asks again when the answer got lost on the way (an upload of that name that is there is a new one)
    const had = typeof input.line === 'string' ? (await readRecord(slug)).page.lines[input.line] : undefined;
    if (src && had?.upload === input.file && !(await exists(src))) return recordView(slug);
    const { film, list, page, save } = await readFor(slug, input.rev);
    const line = list.scenes.flatMap((s) => s.lines).find((l) => l.id === input.line);
    if (!line) throw new RecordRefused('That line is not in the list any more. Look again.', 409, true);
    if (!line.words) throw new RecordRefused('That line is only a sound, and is not recorded here.', 409);
    if (!src) throw new RecordRefused('it did not arrive.', 400);
    const done = () => fs.rm(src, { force: true });
    const sound = await soundOf(src).catch(async (e: unknown) => { if (e instanceof RecordRefused && e.sound) await done(); throw e; });
    const file = `${await nextTake(film, line.id)}.${sound.ext}`;
    await new Writer('record page', film.show).copyNew(src, path.join(film.dir, file), `the owner's recording of ${line.id}`);
    await save({ ...page, rev: page.rev + 1, lines: { ...page.lines, [line.id]: { file, words: line.words, fold: line.fold, seconds: sound.seconds, at: new Date().toISOString(), upload: String(input.file) } } }, `${line.id}: ${file}`);
    await done();
    return recordView(slug);
  });
}

/** My voice or AI voice, for a whole character. Nothing is asked for or paid here: Send tells it. */
export function chooseVoice(slug: string, input: { character?: unknown; voice?: unknown; rev?: unknown }): Promise<RecordView> {
  return inTurn(slug, async () => {
    const { list, page, save } = await readFor(slug, input.rev);
    const c = list.characters.find((x) => x.id === input.character);
    if (!c || (input.voice !== 'own' && input.voice !== 'ai')) throw new RecordRefused('That choice does not read. Look again.', 400, true);
    await save({ ...page, rev: page.rev + 1, voices: { ...page.voices, [personOf(c.id)]: input.voice } }, `${personOf(c.id)}: ${input.voice === 'own' ? 'the owner’s voice' : 'an AI voice'}`);
    return recordView(slug);
  });
}
