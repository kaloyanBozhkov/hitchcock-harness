// What the owner recorded on a film's record page and what became of it, all in <film>/voices/record/:
//   page.json           the app's own, and the only file here that is written over: `rev`, who speaks (My voice or AI voice), and for each line the
//                       recording that counts, with the words it was spoken for, what was heard in it (check.ts) and the owner's answer
//   submitted-<n>.json  one press of Send (send.ts), never changed
//   (../polish.json     how the lines sound in the film: hear.ts)
//   filed-<n>.json      what became of each line of it (the studio's record_page.py file writes it, after each line)
// The recordings are in <film>/audio/own/, V05-page-1.m4a and on, as they came: none is ever changed, written over or deleted.
// Where a line stands is worked out from these files each time, so it is the same after a reload, in another tab and after
// the app stopped halfway. A change says which `rev` it saw; one that saw an older page is refused, and that page looks again.
import { promises as fs } from 'node:fs';
import path from 'node:path';
import { DEFAULT_HOW, isHow, type How } from '@/lib/how';
import { personOf } from '@/lib/person';
import { universeOf } from '@/lib/universe';
import { asNumber, asRecord, asString, exists, readText } from '../films/util';
import type { FilmTarget } from '../actions/film';
import { Writer } from '../actions/writes';
import { readUniverses } from '../library/universes';
import { uploadPath } from '../uploads';
import { hearing, listenTo, toBeHeard, type Check } from './check';
import { buildAgain, chosen, differs, hearLine, howOf, isBuilding, readChoices, saveChoices, thenBuild, tryAgain, type Edit, type LineSound } from './hear';
import { alive, sinceStart } from './alive';
import { cutEach, isCut, placeOf, toCome, whyNot, type NotTaken } from './fromTalk';
import { isTalking } from './queue';
import { inTurnOf, shared } from './shared';
import { filmNow, isOld, openList, RecordRefused, type GoesOn, type InTalk, type List, type ListCharacter, type ListLine } from './sheet';
import { soundOf } from './sound';
import { aboutSeconds, boxHere, boxVoices, type BoxVoice } from './voices';

export type Voice = 'own' | 'ai';
/** The owner's answer when they said it in other words: their words are to stand, or it was only heard wrong. */
export type Said = 'mine' | 'script';
/** todo: to record (`was`: the words it was recorded for, when they changed)
 *  listening: the Mac hears it now · right: it says the line · words: said otherwise, and the owner is asked · nothing: no words in it ·
 *  recorded: here, and not checked · mine, said: asked and answered (their words stand; it was only heard wrong)
 *  sent: being put in · in: in the film · kept: their words are to come into the script, and the recording waits for them ·
 *  failed: the Mac could not put it in · cut: the app stopped before its turn. */
export type Step = 'todo' | 'listening' | 'right' | 'words' | 'nothing' | 'recorded' | 'mine' | 'said' | 'sent' | 'in' | 'kept' | 'failed' | 'cut';
/** The steps from which a line goes with the next Send. */
export const SENDABLE: readonly Step[] = ['recorded', 'right', 'mine', 'said', 'failed', 'cut'];

/** A line's sound (its place in the repo, or an address of the app's), and how long it is quiet before its first word and after its
 *  last, in seconds. */
export interface Spoken { path: string; seconds: number; lead?: number; tail?: number }
export interface RecordLine extends Omit<ListLine, 'fold'> { step: Step; was?: string; heard?: string; /** It says another line, so it was not heard wrong. */ another?: true; /** An earlier recording of these words is in the film, and stays there. */ stays?: true; /** The script has the owner's own words now. */ yours?: true; /** It was to be checked, and could not be. */ unchecked?: true; /** Its recording is out of the owner's talk. */ from?: 'talk'; /** … and is still being cut out of it. */ coming?: true; /** They said it in the talk, and it is to be recorded all the same: why, and that place to hear. */ notTaken?: { why: NotTaken; hear?: Spoken }; recording?: { path: string; seconds: number };
  /** What the film has of it, when it says these words: an AI voice, or the owner's own, where they speak the character. */ spoken?: Spoken;
  /** How it is to sound, and before and after that. */ how: How; sound?: LineSound; /** In the film it sounds as before: it is being built again, or could not be. own: it is there in the owner's own voice, as other words came
   *  out in the one chosen (`came`), or it could not be made. kept: it is there in the voice chosen, with the edit from before, as the new one could
   *  not be made, or came out with other words (`came`). */ film?: 'changing' | 'old' | 'own' | 'kept'; came?: string; /** Nobody checked the words that the film's line says in the voice chosen. */ unheard?: true }
export interface RecordCharacter { id: string; name: string; language?: string; /** The owner speaks them. */ own?: true; picture?: string; /** How their lines sound, but for one with a choice of its own. */ how: How; /** The voice of the voice box their lines are said in (voices.ts); none: the owner's own. */ as?: string; /** So many of their lines are being made in it, in about so many seconds altogether (none: nobody measured it). */ making?: { lines: number; about?: number }; /** They were to be the owner's, are to have an AI voice now, and nobody was told yet. */ untold?: true;
  /** The voice they have in the film's universe, when they have one there (`as` and `how` as above). `same`: it is the one they have here. */ home?: { universe: string; how: How; as?: string; same?: true } }
export interface RecordScene { id: string; /** "S2.1", as every page of the film names it. */ label: string; title: string; happens: string; people: string[]; /** The place's picked background. */ picture?: string; /** The newest quick look at the scene, a 480p clip with sound (take.py --look). */ clip?: string; lines: RecordLine[] }
export interface RecordSheet { characters: RecordCharacter[]; scenes: RecordScene[]; /** script.md or voices/spec.py is not the one the list was made from. */ changed?: true; /** What was sent is being put in now. */ filing?: true; /** Its checks wait for a part of a talk that is being written down. */ talk?: true; /** Alma did not hear of the last lines. */ unheard?: true; /** How the lines sound can't be read or changed. */ unread?: true;
  /** The voices of the voice box, where it is or was on this Mac, or one of them is chosen. */ voices?: BoxVoice[]; /** None can be made: the voice box is not here (any more), or has to be put right. */ boxless?: 'none' | 'broken' }
/** `sheet`: null while there is no list yet. */
export interface RecordView { film: { slug: string; title: string }; rev: number; sheet: RecordSheet | null }

interface Take { file: string; /** Cut out of the talk the film is made from, and no recording of this page's (fromTalk.ts). */ from?: 'talk'; /** Where in the talk (fromTalk.ts placeOf()). */ place?: string; words: string; fold: string; seconds: number; at: string; /** The upload it came from, so that the same one asked for twice is taken once. */ upload: string; check?: Check; answer?: Said; /** The last submission there was when it was answered. */ after?: number }
/** `voices`: by person (C01, never a look of theirs). */
interface PageFile { version: 1; rev: number; /** The last submission that Alma has heard of, or that was none of hers (send.ts). */ told?: number; /** One she is being told of: found by an app that did not begin it, it may never have reached her, and is told again. */ telling?: number; voices: Record<string, Voice>; lines: Record<string, Take> }
export interface Submission { version: 1; submission: number; at: string; goes_on: GoesOn; sums: Record<string, string>; /** The people the owner wants an AI voice for (C01). */ ai: string[]; lines: { line: string; character: string; recording: string; words: string; answer?: Said; heard?: string }[] }
/** A line's result as record_page.py writes it (its docstring has the fields). */
export interface Filed { line: string; state: string; recording?: string; heard?: string; fold?: string; another?: boolean; script?: string; why?: string; at?: Record<string, number> }
export interface Sent extends Submission { filed: Filed[]; finished: boolean; missing: string[]; /** Lines that are only a sound, and still to be made. */ sounds: string[]; running: boolean }

export const DIR = 'voices/record';
const OWN = 'audio/own';
/** `jobs`: submissions this server is filing now, by film; `telling`: films whose Alma is being told; `heard`: the last submission
 *  she has, also when page.json could not take it; `unheard`: films where telling her did not work, how often, and until when she is
 *  left alone. */
export const now = shared('__hhRecord', 1, { jobs: new Map<string, number>(), turns: new Map<string, Promise<unknown>>(), telling: new Set<string>(), heard: new Map<string, number>(), unheard: new Map<string, { tries: number; until: number }>() });

/** One change of a film's page at a time. */
export const inTurn = inTurnOf(now.turns);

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

interface Built { file: string; own: boolean; words: string; seconds: number; lead?: number; tail?: number }
/** The film's lines by audio/lines.json. `there`: those with a recording of the owner's, whoever filed it, "V05" → the recording; and
 *  the edit each was built with. `built`: every line with a sound, an AI voice's too. */
async function inFilm(film: FilmTarget): Promise<{ there: Map<string, string>; edits: Map<string, Edit>; built: Map<string, Built> }> {
  let lines: unknown;
  try { lines = JSON.parse((await readText(path.join(film.dir, 'audio', 'lines.json'))) ?? '[]'); } catch { lines = []; }
  const own = (Array.isArray(lines) ? lines : []).map(asRecord).flatMap((l) => {
    const take = asRecord(Array.isArray(l?.takes) ? l.takes[0] : undefined);
    const [id, from, polish] = [asString(l?.id), asString(take?.recording), asRecord(take?.polish)];
    const [how, as, came, failed] = [polish?.how, asString(polish?.said_as), asString(polish?.other_words), polish?.no_voice !== undefined];
    const no = asRecord(polish?.not_built);
    const [wanted, said] = [no?.how, asString(no?.other_words)];
    // record.py marks one to check when Whisper did not hear its words in the other voice; the recording had them all the same
    return l?.own === true && (l.verified === true || as) && id && from ? [{ id, from, ...(isHow(how) ? { edit: { how, ...(as && { as }), ...(came !== undefined && { came }), ...(failed && { failed: true as const }), ...(isHow(wanted) && { kept: { how: wanted, ...(said !== undefined && { came: said }) } }), ...(polish?.unheard === true && { unheard: true as const }) } } : {}) }] : [];
  });
  const built = (Array.isArray(lines) ? lines : []).map(asRecord).flatMap((l): [string, Built][] => {
    const [id, file, text, seconds, start, end] = [asString(l?.id), asString(l?.file), asString(l?.text), asNumber(l?.seconds), asNumber(l?.speech_start), asNumber(l?.speech_end)];
    // a file of the film's own; an older list has it from audio/ on
    const rel = file && !path.isAbsolute(file) ? path.normalize(file) : undefined;
    if (!id || !rel || rel.startsWith('..') || text === undefined || !seconds) return [];
    return [[id, { file: rel.startsWith('audio/') ? rel : `audio/${rel}`, own: l?.own === true, words: text.replace(/\s*\(beat\)\s*/g, ' ').trim(), seconds, ...(start !== undefined && end !== undefined ? { lead: start, tail: Math.max(0, seconds - end) } : {}) }]];
  });
  return { built: new Map(built), there: new Map(own.map((l) => [l.id, l.from])), edits: new Map(own.flatMap((l): [string, Edit][] => (l.edit ? [[l.id, l.edit]] : []))) };
}

type Stand = Pick<RecordLine, 'step' | 'was' | 'heard' | 'another' | 'stays' | 'yours' | 'unchecked'> & { /** What was heard, as words are compared. */ fold?: string };
function stands(line: ListLine, take: Take | undefined, { sent, there }: { sent: Sent[]; there: Map<string, string> }, listening: boolean): Stand {
  if (!take) return { step: 'todo' };
  // the owner's own words, which the script has now
  const yours = take.answer === 'mine' && take.check?.fold === line.fold;
  if (take.fold !== line.fold && take.words !== line.words && !yours) return { step: 'todo', was: take.words };
  if (there.get(line.id) === take.file) return { step: 'in' };
  const asked = (x: { heard?: string; fold?: string; another?: boolean } | undefined): Stand => ({ step: 'words', heard: asString(x?.heard) ?? '', fold: asString(x?.fold) ?? '', ...(x?.another ? { another: true as const } : {}) });
  const stays = there.has(line.id) || sent.some((s) => s.lines.some((l) => l.line === line.id && l.words === line.words) && s.filed.some((f) => f.line === line.id && f.state === 'in')) ? { stays: true as const } : {};
  const answered: Stand | undefined = take.answer && { ...asked(take.check), step: take.answer === 'mine' ? 'mine' : 'said' };

  const last = sent.findLast((s) => s.lines.some((l) => l.line === line.id && l.recording === take.file));
  const got = last?.filed.find((f) => f.line === line.id);
  if (last && !got) return { step: last.running ? 'sent' : 'cut' };
  if (yours && got?.state !== 'failed' && got?.state !== 'in') return { step: 'right', yours: true };
  switch (got?.state) {
    case undefined: break;
    case 'in': return { step: 'in' };
    case 'mine': return { step: 'kept', heard: take.check?.heard };
    case 'nothing': return { step: 'nothing', ...stays };
    // answered since, or to be asked (again)
    case 'words': return answered && (take.after ?? 0) >= last!.submission ? answered : { ...asked(got), ...stays };
    default: return { step: 'failed', ...(yours ? { yours: true as const } : {}) };
  }
  if (answered) return answered;
  if (listening) return { step: 'listening' };
  switch (take.check?.state) {
    case 'right': return { step: 'right' };
    case 'words': return { ...asked(take.check), ...stays };
    case 'nothing': return { step: 'nothing', ...stays };
    case 'failed': return { step: 'recorded', unchecked: true };
    default: return { step: 'recorded' };
  }
}

/** Whether a cut out of the talk is still the line's: not once the film has a recording of the owner's; and one that was not sent yet only while
 *  the list has the line at the same place, as a part can be left out since, or recorded again. (A talk that is gone altogether changes no place.) */
function counts(list: List, id: string, take: Take, { sent, there }: { sent: Sent[]; there: Map<string, string> }, recorded: boolean): boolean {
  if (recorded) return false;
  if (there.get(id) === take.file || sent.some((s) => s.lines.some((l) => l.recording === take.file))) return true;
  const line = list.scenes.flatMap((s) => s.lines).find((l) => l.id === id);
  return !!line && placeOf(list, line) === take.place;
}

/** Everything a change needs to know, read once in its turn. */
export async function readRecord(slug: string) {
  const { film, list } = await openList(slug);
  // before the film is read and after it: lines that are done since, or chosen anew, are not taken for ones that nobody builds
  const before = isBuilding(film);
  const building = (): boolean => before || isBuilding(film);
  const listening = hearing(film);
  const [{ page: kept_, text }, sent, { there, edits, built }, choices] = await Promise.all([readPage(film), submissions(film), inFilm(film), readChoices(film)]);
  /** The owner's recording that the film's line was made from; '' for one that nobody can say. */
  const madeOf = (line: string): string | undefined => there.get(line) ?? (built.get(line)?.own ? '' : undefined);
  /** A recording of the owner's own is in the film: not one that was cut out of their talk. */
  const recorded = (line: string): boolean => { const file = madeOf(line); return file !== undefined && !isCut(file); };
  const page = list?.talk ? { ...kept_, lines: Object.fromEntries(Object.entries(kept_.lines).filter(([id, t]) => t.from !== 'talk' || counts(list, id, t, { sent, there }, recorded(id)))) } : kept_;
  const stand = (l: ListLine): Stand => {
    const take = page.lines[l.id];
    // one that came through the chat, in a film from a talk
    if (!take && list?.talk && recorded(l.id) && built.get(l.id)?.words === l.words) return { step: 'in' };
    return stands(l, take, { sent, there }, !!take && listening(take.file));
  };
  /** In the film, and with another edit than it is to have. */
  const sounds = (l: ListLine): boolean => !choices.broken && stand(l).step === 'in' && differs(choices, l.id, l.character, edits.get(l.id));
  /** In the film in the owner's own voice, though another was chosen: with the words that came out in that one, or none when it failed. */
  const came = (l: ListLine): { came?: string } | undefined => { const e = edits.get(l.id); return e && (e.came !== undefined || e.failed) && stand(l).step === 'in' && !sounds(l) ? { came: e.came } : undefined; };
  /** The new edit was tried for a line in this voice, and the film kept the one before. */
  const kept = (l: ListLine): { came?: string } | undefined => { const e = edits.get(l.id); return e?.as && e.as === choices.voices?.[l.character] && e.kept?.how === howOf(choices, l.id, l.character) ? { came: e.kept.came } : undefined; };
  return { film, list, page, sent, stand, choices, sounds, came, kept, unheard: (l: ListLine): boolean => !!edits.get(l.id)?.unheard, madeOf, built, building, save: (next: PageFile, note: string) => savePage(film, text, next, note) };
}
type Read = Awaited<ReturnType<typeof readRecord>>;

/** The newest quick look at a scene: blender/S1/S1-look-3.mp4. */
async function clipOf(film: FilmTarget, scene: string): Promise<string | undefined> {
  const names = await fs.readdir(path.join(film.dir, 'blender', scene)).catch(() => [] as string[]);
  const n = Math.max(0, ...names.map((f) => (f.startsWith(`${scene}-look-`) ? Number(/^(\d+)\.mp4$/.exec(f.slice(`${scene}-look-`.length))?.[1] ?? 0) : 0)));
  return n ? film.show(path.join(film.dir, 'blender', scene, `${scene}-look-${n}.mp4`)) : undefined;
}

/** How a line is to sound, and what it says. */
const voiceOf = (list: List, choices: Parameters<typeof howOf>[0], l: ListLine) => ({ how: howOf(choices, l.id, l.character), as: choices.voices?.[l.character], words: l.words, language: list.characters.find((c) => c.id === l.character)?.language });

/** The characters the owner speaks: chosen on the page, else as the list or the film has it (`own`). */
const spokenBy = (list: List, page: PageFile, own: (id: string) => boolean): Set<string> =>
  new Set(list.characters.filter((c) => (page.voices[personOf(c.id)] ?? (c.own || own(c.id) ? 'own' : 'ai')) === 'own').map((c) => c.id));
/** A place in a talk, played from there and to its end only (Sound.tsx). */
const placeInTalk = (talk: string, { recording, start, end }: InTalk): Spoken => ({ path: `/api/talks/${talk}/sound/${recording}#t=${start},${end}`, seconds: end - start });
function notTakenOf(film: FilmTarget, list: List, l: ListLine): Pick<RecordLine, 'notTaken'> {
  const why = whyNot(film, list, l);
  return why ? { notTaken: { why, ...(why !== 'gone' ? { hear: placeInTalk(list.talk!, l.talk!) } : {}) } } : {};
}
/** Their lines that are still to come out of the talk. */
const toCut = (film: FilmTarget, list: List, page: PageFile, madeOf: (line: string) => string | undefined, mine: ReadonlySet<string>): ListLine[] =>
  list.scenes.flatMap((s) => s.lines).filter((l) => mine.has(l.character) && toCome(film, list, l, page.lines[l.id], madeOf(l.id)));

/** Each character's voice in the film's universe, where the list says who they are there (record_page.py make); none for one that is gone. */
async function homeVoices(film: FilmTarget, list: List, choices: Parameters<typeof howOf>[0], voices: BoxVoice[]): Promise<Map<string, RecordCharacter['home']>> {
  const universe = film.project && list.characters.some((c) => c.member) ? universeOf(film.project, (await readUniverses()).universes) : undefined;
  return new Map(list.characters.flatMap(({ id, member }) => {
    const v = member !== undefined && universe && Object.hasOwn(universe.voices, member) ? universe.voices[member] : undefined;
    if (!v || (v.voice !== 'own' && !voices.some((x) => x.id === v.voice))) return [];
    const [as, how] = [v.voice === 'own' ? undefined : v.voice, v.how ?? DEFAULT_HOW];
    return [[id, { universe: universe!.name, how, ...(as ? { as } : {}), ...(as === choices.voices?.[id] && how === howOf(choices, id, id) ? { same: true as const } : {}) }] as const];
  }));
}

async function sheetOf(film: FilmTarget, list: List, { page, sent, stand, choices, sounds, came, kept, unheard, madeOf, built, building }: Read): Promise<RecordSheet> {
  const [has, old, here, voices] = await Promise.all([filmNow(film, list), isOld(film, list), boxHere(), boxVoices()]);
  const homes = await homeVoices(film, list, choices, voices);
  const told = new Set(sent.at(-1)?.ai);
  const theirs = (c: ListCharacter): boolean => c.own || has.own(c.id);
  const mine = spokenBy(list, page, has.own);
  const coming = new Set(old ? [] : toCut(film, list, page, madeOf, mine).map((l) => l.id));
  const heard = new Map(await Promise.all(list.scenes.flatMap((s) => s.lines).filter((l) => mine.has(l.character) && page.lines[l.id] && stand(l).was === undefined)
    .map(async (l) => [l.id, await hearLine(film, l.id, page.lines[l.id].file, voiceOf(list, choices, l), !!page.lines[l.id].check)] as const)));
  const other = list.characters.some((c) => mine.has(c.id) && choices.voices?.[c.id]);
  // what a character's voice still has to be made for, said once: they are made one after the other
  const making = new Map(await Promise.all(list.characters.map(async (c) => {
    const lengths = !choices.voices?.[c.id] || here !== 'here' ? [] : list.scenes.flatMap((s) => s.lines).filter((l) => l.character === c.id).flatMap((l) => {
      const s = heard.get(l.id);
      return s?.state === 'ready' ? (s.making ? [s.seconds] : []) : s?.state === 'preparing' ? [page.lines[l.id].seconds] : [];
    });
    return [c.id, lengths.length ? { lines: lengths.length, about: await aboutSeconds(lengths) } : undefined] as const;
  })));
  const clips = new Map(await Promise.all(list.scenes.map(async (s) => [s.id, await clipOf(film, s.id)] as const)));
  // a file that says other words than the script does now, or in the voice the owner took over, is no line of this scene
  const spoken = new Map((await Promise.all(list.scenes.flatMap((s) => s.lines).map(async (l): Promise<[string, Spoken][]> => {
    const b = built.get(l.id);
    if (!b || b.words !== l.words || (mine.has(l.character) && !b.own)) return [];
    const file = path.join(film.dir, b.file);
    const s = await fs.stat(file).catch(() => undefined);
    if (!s) return [];
    // a line made again has the same name, and a browser keeps a file for an hour (sendMedia.ts): its time and size make it another address
    return [[l.id, { path: `/api/media?${new URLSearchParams({ p: film.show(file), v: `${Math.round(s.mtimeMs)}-${s.size}` })}`, seconds: b.seconds, ...(b.lead !== undefined ? { lead: b.lead, tail: b.tail } : {}) }]];
  }))).flat());
  return {
    characters: list.characters.map((c) => {
      const picture = has.face(c.id);
      const { id, name, language } = c;
      return { id, name, ...(language ? { language } : {}), how: howOf(choices, c.id, c.id), ...(choices.voices?.[c.id] ? { as: choices.voices[c.id] } : {}), ...(making.get(c.id) ? { making: making.get(c.id) } : {}), ...(mine.has(c.id) ? { own: true as const } : theirs(c) && !told.has(personOf(c.id)) ? { untold: true as const } : {}), ...(homes.has(c.id) ? { home: homes.get(c.id) } : {}), ...(picture ? { picture } : {}) };
    }),
    scenes: list.scenes.map((s) => {
      const picture = has.background(s.id);
      const clip = clips.get(s.id);
      return {
        id: s.id, label: has.label(s.id), title: s.title, happens: s.happens, people: s.people, ...(picture ? { picture } : {}), ...(clip ? { clip } : {}),
        lines: s.lines.map((line): RecordLine => {
          const { id, character, feeling, words, read, gap } = line;
          const l = { id, character, feeling, words, read, gap, ...(spoken.has(id) ? { spoken: spoken.get(id) } : {}) };
          const take = page.lines[id];
          const at = { ...stand(line) };
          delete at.fold;
          const other = at.was !== undefined;
          if (take?.from) delete at.was;             // cut out of the talk: the owner recorded nothing that they need to be told of
          const sound = heard.get(id);
          return { ...l, ...at, ...(take?.from && !other ? { from: take.from } : {}), ...(coming.has(id) ? { coming: true as const } : {}), ...(mine.has(character) && at.step === 'todo' ? notTakenOf(film, list, line) : {}), how: howOf(choices, id, character), ...(sound ? { sound } : {}), ...(mine.has(character) && sounds(line) ? building() ? { film: 'changing' as const } : kept(line) ? { film: 'kept' as const, ...kept(line) } : { film: 'old' as const } : mine.has(character) && came(line) ? { film: building() ? 'changing' as const : 'own' as const, ...came(line) } : mine.has(character) && at.step === 'in' && unheard(line) ? { unheard: true as const } : {}), ...(take && !other ? { recording: { path: film.show(path.join(film.dir, take.file)), seconds: take.seconds } } : {}) };
        }),
      };
    }),
    ...(isTalking() ? { talk: true as const } : {}), ...(old ? { changed: true as const } : {}), ...(choices.broken ? { unread: true as const } : {}), ...((here !== 'none' || other) && voices.length ? { voices, ...(here !== 'here' ? { boxless: here } : {}) } : {}), ...(sent.some((s) => s.running) ? { filing: true as const } : {}), ...(now.unheard.has(film.slug) && sent.some((s) => !s.running && s.submission > Math.max(page.told ?? 0, now.heard.get(film.slug) ?? 0)) ? { unheard: true as const } : {}),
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
    const { film, list, page, choices, save } = await readFor(slug, input.rev);
    const line = list.scenes.flatMap((s) => s.lines).find((l) => l.id === input.line);
    if (!line) throw new RecordRefused('That line is not in the list any more. Look again.', 409, true);
    if (!line.words) throw new RecordRefused('That line is only a sound, and is not recorded here.', 409);
    if (!src) throw new RecordRefused('it did not arrive.', 400);
    const done = () => fs.rm(src, { force: true });
    const sound = await soundOf(src).catch(async (e: unknown) => { if (e instanceof RecordRefused && e.sound) await done(); throw e; });
    const file = `${await nextTake(film, line.id)}.${sound.ext}`;
    await new Writer('record page', film.show).copyNew(src, path.join(film.dir, file), `the owner's recording of ${line.id}`);
    await toBeHeard(film, file, () => save({ ...page, rev: page.rev + 1, lines: { ...page.lines, [line.id]: { file, words: line.words, fold: line.fold, seconds: sound.seconds, at: new Date().toISOString(), upload: String(input.file) } } }, `${line.id}: ${file}`));
    void hearLine(film, line.id, file, voiceOf(list, choices, line), false, true);      // first, as it takes seconds, and says whether to record again
    listenTo(film, line.id, file, (check) => keepCheck(slug, line.id, file, check));
    await done();
    return recordView(slug);
  });
}

/** What was heard, written beside the recording it was heard in, when that is still the line's. It is no change of the owner's, so
 *  `rev` stays and no page is out of date by it. */
function keepCheck(slug: string, line: string, file: string, check: Check): Promise<void> {
  return inTurn(slug, async () => {
    const { page, save } = await readRecord(slug);
    if (page.lines[line]?.file === file) await save({ ...page, lines: { ...page.lines, [line]: { ...page.lines[line], check } } }, `${line}: listened to, ${check.state}`);
  });
}

/** After a look at the page: the lines that are in the owner's talk are cut out of it, behind the answer. Each becomes the line's recording, when
 *  nothing else came to be that meanwhile. It is no change of the owner's, so `rev` stays, as in keepCheck(). */
export async function cutFromTalk(slug: string): Promise<void> {
  const first = async () => {
    const { film, list, page, madeOf } = await readRecord(slug);
    if (!list?.talk || (await isOld(film, list))) return undefined;
    const line = toCut(film, list, page, madeOf, spokenBy(list, page, (await filmNow(film, list)).own))[0];
    return line && { list, line };
  };
  const { film } = await openList(slug);
  if (await first()) cutEach(film, first, (at, line, { file, seconds }) => inTurn(slug, async () => {
    const { list, page, madeOf, save } = await readRecord(slug);
    const l = list?.scenes.flatMap((s) => s.lines).find((x) => x.id === line.id && x.fold === line.fold);
    if (!l || placeOf(list!, l) !== placeOf(at, line) || !toCome(film, list!, l, page.lines[l.id], madeOf(l.id))) return;
    await save({ ...page, lines: { ...page.lines, [l.id]: { file, from: 'talk', place: placeOf(list!, l), words: l.words, fold: l.fold, seconds, at: new Date().toISOString(), upload: '', check: { state: 'right' } } } }, `${l.id}: out of the talk, ${file}`);
  }));
}

/** The owner's answer to "You said it differently", for this line and this recording only; 'none' takes it back, and they are asked
 *  again. Nothing is changed in the script here: their words are told with Send. */
export function answerWords(slug: string, input: { line?: unknown; answer?: unknown; rev?: unknown }): Promise<RecordView> {
  return inTurn(slug, async () => {
    const { list, page, sent, stand, save } = await readFor(slug, input.rev);
    const line = list.scenes.flatMap((s) => s.lines).find((l) => l.id === input.line);
    const at = line && stand(line);
    if (!line || !at || !['words', 'mine', 'said'].includes(at.step) || (input.answer !== 'mine' && input.answer !== 'script' && input.answer !== 'none') || (input.answer === 'script' && at.another) || !at.heard)
      throw new RecordRefused('That answer does not fit the line any more. Look again.', 409, true);
    const check: Check = { state: 'words', heard: at.heard, fold: at.fold ?? '', ...(at.another ? { another: true as const } : {}) };
    await save({ ...page, rev: page.rev + 1, lines: { ...page.lines, [line.id]: { ...page.lines[line.id], check, answer: input.answer === 'none' ? undefined : input.answer, after: sent.at(-1)?.submission ?? 0 } } }, `${line.id}: ${input.answer === 'mine' ? 'the owner’s words are to stand' : input.answer === 'script' ? 'it was only heard wrong' : 'the answer was taken back'}`);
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

/** How a character's lines sound in the film, or one line of theirs. A line that is to sound as its character's do has no choice of
 *  its own. Lines that are in the film already are built again behind the answer, unless the list is older than the script. */
export function chooseSound(slug: string, input: { character?: unknown; line?: unknown; how?: unknown; rev?: unknown }): Promise<RecordView> {
  return inTurn(slug, async () => {
    const { film, list, page, choices, save } = await readFor(slug, input.rev);
    const c = list.characters.find((x) => x.id === input.character);
    const line = list.scenes.flatMap((s) => s.lines).find((l) => l.id === input.line);
    if (!isHow(input.how) || !c === !line) throw new RecordRefused('That choice does not read. Look again.', 400, true);
    const how = input.how;
    const hows = { ...choices.hows };
    if (line) {
      if (howOf({ hows }, line.character, line.character) === how && chosen({ hows }, line.character, line.character)) delete hows[line.id];
      else hows[line.id] = how;
    } else for (const x of list.characters) if (personOf(x.id) === personOf(c!.id)) hows[x.id] = how;      // a look of theirs has the same voice
    return soundsAnew(slug, film, list, { changed: (l) => l === line?.id || (!!c && speaks(list, l) === personOf(c.id)) }, async () => {
      await saveChoices(film, choices, hows, `${line?.id ?? c!.id}: ${how}`);
      await save({ ...page, rev: page.rev + 1 }, `${line?.id ?? personOf(c!.id)} sounds ${how}`);
    });
  });
}

/** Another go at a line whose sound could not be made as chosen: what there is to hear of it, and the film's, where it is in it. Nothing is
 *  chosen by it. */
export function sayAgain(slug: string, input: { line?: unknown; rev?: unknown }): Promise<RecordView> {
  return inTurn(slug, async () => {
    const { film, list, page, stand } = await readFor(slug, input.rev);
    const line = list.scenes.flatMap((s) => s.lines).find((l) => l.id === input.line);
    if (!line || !page.lines[line.id]) throw new RecordRefused('That line is not here any more. Look again.', 409, true);
    tryAgain(film, page.lines[line.id].file);
    return stand(line).step === 'in' ? soundsAnew(slug, film, list, { once: line.id, changed: () => false }) : recordView(slug);
  });
}

/** The person who says a line. */
const speaks = (list: List, line: string): string | undefined => { const l = list.scenes.flatMap((s) => s.lines).find((x) => x.id === line); return l && personOf(l.character); };

/** The page after a choice of how lines sound, which `write` writes down; those that are in the film are built again behind it. */
async function soundsAnew(slug: string, film: FilmTarget, list: List, press: Parameters<typeof buildAgain>[2], write: () => Promise<void> = async () => undefined): Promise<RecordView> {
  if (await isOld(film, list)) { await write(); return recordView(slug); }
  const begin = await thenBuild(film, write, () => buildAgain(film, async (once) => {
    const r = await readRecord(slug);
    const old = !r.list || (await isOld(r.film, r.list));
    const lines = old ? [] : r.list!.scenes.flatMap((s) => s.lines).filter((l) => r.sounds(l) || (once.has(l.id) && !!r.came(l)));
    return { lines: lines.map((l) => ({ id: l.id, voiced: !!r.choices.voices?.[l.character] })), filing: r.sent.some((s) => s.running) };
  }, press));
  try { return await recordView(slug); } finally { begin(); }
}

/** Whose voice a character's lines are said in: the owner's own, or one of the voice box's (voices.ts), after the edit. As with the edit,
 *  lines that are in the film already are built again behind the answer. The one that is chosen already: another try at what could not
 *  be made. `how`: with that edit. Their own voice is a choice, too: it is written down with its edit, so that the universe's doesn't come in its place. */
export function chooseWhose(slug: string, input: { character?: unknown; whose?: unknown; how?: unknown; rev?: unknown }): Promise<RecordView> {
  return inTurn(slug, async () => {
    const { film, list, page, choices, save } = await readFor(slug, input.rev);
    const c = list.characters.find((x) => x.id === input.character);
    const whose = input.whose === 'own' ? undefined : (await boxVoices()).find((v) => v.id === input.whose);
    const how = input.how;
    if (!c || (input.whose !== 'own' && !whose) || (how !== undefined && !isHow(how))) throw new RecordRefused('That choice does not read. Look again.', 400, true);
    const here = whose ? await boxHere() : 'here';
    if (here !== 'here') throw new RecordRefused(here === 'none' ? 'The other voices are not on your Mac yet.' : 'The other voices on your Mac have to be put right first. Tell whoever gave you the link.', 409);
    const [voices, hows] = [{ ...choices.voices }, { ...choices.hows }];
    for (const x of list.characters) if (personOf(x.id) === personOf(c.id)) {
      if (whose) voices[x.id] = whose.id; else delete voices[x.id];
      if (how || !whose) hows[x.id] = how ?? howOf(choices, x.id, x.id);
    }
    return soundsAnew(slug, film, list, { changed: (l) => speaks(list, l) === personOf(c.id) }, async () => {
      await saveChoices(film, choices, hows, `${c.id}: ${whose?.id ?? 'the owner’s own voice'}`, voices);
      tryAgain(film);
      await save({ ...page, rev: page.rev + 1 }, `${personOf(c.id)} speaks as ${whose?.id ?? 'the owner'}`);
    });
  });
}
