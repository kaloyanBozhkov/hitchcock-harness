// A character's default voice (library/models.ts ModelVoice): which voices may be one, what can be heard and chosen on its
// page, and whether the one it has is the owner's choice.
// - Allowed: a preset of a fal.ai voice service that is on; a recording that Chatterbox copies; a MiniMax clone whose
//   clip is kept with it. They are what a film can speak in again at any later time. Every other voice is refused in one
//   line (refusal). The presets and the settings each service takes are the studio's (tools/voices/fal_voices.json).
// - Heard and chosen: the candidates of the voice rounds in the model's bench (bench/voices/options.json, written by
//   tools/voices/fal_tts.py), the library's voices, and the voices it had before.
// - The owner's: the choice is a click in the log (click.ts), under one sum over the fal voice, its settings and its
//   recordings, so it holds for that voice and no other. A voice in meta.json without that click is not used: the
//   approved version stays ready, and a film casts it without a voice (ready.ts castReady).
import { createHash } from 'node:crypto';
import { promises as fs } from 'node:fs';
import path from 'node:path';
import { studioDir } from '../config';
import { falSettings } from '../fal';
import { isFile, WriteRefused, type Writer } from '../actions/writes';
import { falId, ModelRefused, ownFile, sumOf, voiceProblems, type ModelEntry, type ModelVoice, type NewVoice, type VoiceFile, type VoiceSetting } from '../library/models';
import { readJson } from '../library/sources';
import { getEntry, listLibrary, type LibraryMeta } from '../library/store';
import { contentTypeOf } from '../media';
import { voiceName } from '../../lib/workshop';
import { voiceClicks, type ApprovalLine } from './click';

// ---- Which voices may be a default

interface Service { label: string; on: boolean; kind?: 'clones' | 'reference' | 'any'; presets: Map<string, string>; settings: string[] }
/** The voice services by endpoint: the studio's list, with the label of each and whether it is on (.env.local). */
export async function services(): Promise<Map<string, Service>> {
  const file = (await readJson(path.join(studioDir(), 'tools', 'voices', 'fal_voices.json'))) as { endpoints?: Record<string, { ids?: Service['kind']; settings?: string[]; voices?: { id: string; gender?: string; words?: string | null }[] }> } | undefined;
  const catalogue = (await readJson(path.join(studioDir(), 'tools', 'fal', 'endpoints.json'))) as { endpoints?: Record<string, { label?: string }> } | undefined;
  const on = new Set(falSettings().endpoints.map((e) => e.id));
  return new Map(Object.entries(file?.endpoints ?? {}).map(([id, e]) => [id, {
    label: catalogue?.endpoints?.[id]?.label ?? id, on: on.has(id), kind: e.ids, settings: e.settings ?? [],
    presets: new Map((e.voices ?? []).map((v) => [v.id, v.words ?? (v.gender && v.gender !== 'neutral' ? v.gender : '')])),
  }]));
}

const plain = (v: unknown): v is VoiceSetting => v === null || ['string', 'number', 'boolean'].includes(typeof v);

/** Why a voice may not be a default, in one line; undefined when it may. `copied` and `cloned`: whether its recording to
 *  copy, or the clip it was cloned from, is there. */
export function refusal(v: { endpoint: string; voice: string; settings: Record<string, unknown>; copied: boolean; cloned: boolean }, all: Map<string, Service>): string | undefined {
  const s = all.get(v.endpoint);
  if (!s) return `This voice is on ${v.endpoint}, which is not a voice service the app knows.`;
  if (!s.on) return `${s.label} is turned off in this app’s settings (.env.local).`;
  const odd = Object.entries(v.settings).find(([k, x]) => !s.settings.includes(k) || !plain(x));
  if (odd) return `It has a setting ${s.label} does not take: ${odd[0]}.`;
  if (v.voice.startsWith('ref:')) return s.kind !== 'reference' ? `${s.label} cannot copy a recording.` : v.copied ? undefined : 'The recording this voice copies is not there.';
  if (s.presets.has(v.voice)) return undefined;
  if (s.kind === 'clones') return v.cloned ? undefined : 'This is a clone, and the recording it was made from is not kept with it. Clones are deleted after 7 unused days, so it could be lost.';
  if (s.kind === 'any') return `This is not one of the ${s.label} presets, so it could be taken away. Choose a preset.`;
  return `${s.label} has no voice called ${v.voice}.`;
}

// ---- One voice, wherever it is

export interface VoiceFacts {
  /** What the owner knows it as: "Roger", "A copied recording", "A cloned voice"; a library voice's own name, "Ada". */
  name: string;
  /** "confident, American"; the preset behind a library voice first, "Sarah, soft, young". */
  words?: string;
  service: string;
  hz?: number;
  seconds?: number;
  /** "stability 0.5" */
  settings: string[];
  /** A clone is deleted after 7 unused days: said beside it, with what a new one costs when that is known (the price list's, €). */
  clone?: { eur?: number };
}
/** A voice to hear and choose. `play`: its recording's address. `n`: its number in the bench, by which the page and Alma call it ("Voice 2"). `of`: its sum, sent back with the press; none when it
 *  cannot be chosen. */
export interface VoiceOption extends VoiceFacts { key: string; n?: number; play?: string; of?: string; refused?: string; current?: true; film?: string }

const factsOf = (v: { endpoint: string; voice: string; settings: Record<string, unknown>; cloned?: boolean }, all: Map<string, Service>, more: { hz?: unknown; seconds?: unknown; known?: string }): VoiceFacts => {
  const s = all.get(v.endpoint);
  const preset = s?.presets.get(v.voice);
  const number = (x: unknown) => (typeof x === 'number' && x > 0 ? x : undefined);
  const clone = preset === undefined && (v.cloned || s?.kind === 'clones') && !v.voice.startsWith('ref:');
  const own = v.voice.startsWith('ref:') ? 'A copied recording' : clone ? 'A cloned voice' : voiceName(v.voice);
  const words = [more.known ? own : '', preset].filter(Boolean).join(', ');
  return {
    name: more.known ?? own, ...(words ? { words } : {}), service: s?.label ?? v.endpoint, hz: number(more.hz), seconds: number(more.seconds),
    settings: Object.entries(v.settings).filter(([, x]) => plain(x)).map(([k, x]) => `${k.split('.').at(-1)!.replace(/_/g, ' ')} ${String(x)}`),
    ...(clone ? { clone: clonePrice() } : {}),
  };
};

/** What a new clone costs, from the price list at the day's rate; its first words are a cent or two more. */
function clonePrice(): { eur?: number } {
  const f = falSettings();
  const usd = f.endpoints.find((e) => e.kind === 'voice-clone')?.usd;
  return usd === undefined ? {} : { eur: usd * f.eurPerUsd };
}
/** What a round of six voices costs at most, €: the dearest service that is on, for a line of about 200 characters. */
function sixCost(all: Map<string, Service>): number | undefined {
  const f = falSettings();
  const usd = Math.max(0, ...f.endpoints.filter((e) => all.has(e.id)).map((e) => e.usd ?? 0));
  return usd ? usd * f.eurPerUsd * 0.2 * 6 : undefined;
}

/** One sum over what a voice is: its service, its voice, its settings and its recordings, whatever they are named. */
const sumOfVoice = (v: { endpoint: string; voice: string; settings: Record<string, unknown> }, preview: string, copied?: string, cloned?: string): string =>
  `sha256:${createHash('sha256').update(JSON.stringify([v.endpoint, copied ? `ref:${copied}` : v.voice, Object.entries(v.settings).sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0)), preview, cloned ?? null])).digest('hex')}`;

const AUDIO = (rel: string): boolean => /^audio\//.test(contentTypeOf(rel) ?? '');
/** A recording that is a file of its folder's own (no link on the way), with its sum. */
async function recording(dir: string, rel: unknown): Promise<VoiceFile | undefined> {
  if (typeof rel !== 'string' || !AUDIO(rel) || !(await ownFile(dir, rel))) return undefined;
  const file = path.join(dir, rel);
  const sum = await sumOf(file);
  return sum ? { file, sum } : undefined;
}

interface Found { option: VoiceOption; next?: NewVoice }
type Raw = { endpoint: string; voice: string; settings: Record<string, unknown>; copied?: VoiceFile; cloned?: VoiceFile; hz?: unknown; seconds?: unknown; known?: string; source: string };
/** A voice from outside meta.json as the page shows it and, when it may be a default, as setVoice takes it. */
function offered(key: string, raw: Raw, preview: VoiceFile | undefined, play: string | undefined, all: Map<string, Service>): Found {
  const facts = factsOf({ ...raw, cloned: !!raw.cloned }, all, raw);
  const why = !preview ? 'Its recording is not there, so nobody can hear what it is.' : refusal({ ...raw, copied: !!raw.copied, cloned: !!raw.cloned }, all);
  if (why || !preview) return { option: { ...facts, key, play, refused: why } };
  const { endpoint, voice, copied, cloned, source } = raw;
  const settings = raw.settings as Record<string, VoiceSetting>;
  const round = (x?: number) => (x === undefined ? null : x);
  return {
    option: { ...facts, key, play, of: sumOfVoice(raw, preview.sum, copied?.sum, cloned?.sum) },
    next: { endpoint, settings, model: facts.service, source: source.slice(0, 400), preview, f0: round(facts.hz), seconds: round(facts.seconds), ...(copied ? { copied } : { voice }), ...(cloned ? { cloned } : {}) },
  };
}

type Loose = Record<string, unknown>;
const obj = (v: unknown): Loose => (v && typeof v === 'object' && !Array.isArray(v) ? (v as Loose) : {});
const fileUrl = (id: string, rel: string, of?: string): string => `/api/workshop/${encodeURIComponent(id)}/file?${new URLSearchParams({ f: rel, ...(of ? { of: of.slice(7, 23) } : {}) }).toString()}`;

/** A voice's source when it came from the library, as fromLibrary writes it: whose it was, and the film. */
const FROM_LIBRARY = /^library: (.+?)(?: · ([^·]+))?$/;
/** A voice meta.json holds (the default, or one before it), its recordings looked at now. */
async function held(m: ModelEntry, v: ModelVoice, key: string, all: Map<string, Service>): Promise<VoiceOption> {
  const ref = v.fal.voice.startsWith('ref:') ? v.fal.voice.slice(4) : undefined;
  const [preview, copied, cloned] = await Promise.all([v.preview, ref, v.fal.clone_of].map((f) => recording(m.dir, f)));
  const [, known, film] = FROM_LIBRARY.exec(v.source) ?? [];
  const facts = factsOf({ ...v.fal, cloned: !!v.fal.clone_of }, all, { hz: v.f0, seconds: v.seconds, known });
  const gone = !preview ? 'Its recording is not there any more.' : undefined;
  const why = gone ?? refusal({ ...v.fal, copied: !!copied, cloned: !!cloned }, all);
  return { ...facts, key, ...(film ? { film } : {}), ...(preview ? { play: fileUrl(m.meta.id, v.preview, preview.sum), of: sumOfVoice(v.fal, preview.sum, copied?.sum, cloned?.sum) } : {}), ...(why ? { refused: why } : {}) };
}

// ---- The default it has, and whether it is the owner's

/** What a film may do with the default voice: `use` only when the owner chose it with a click, it is as it was then and it
 *  can still speak. `why`: what stands in the way, a sentence. `noClick`: that click is what is missing. */
export interface VoiceReady { use: boolean; why?: string; noClick?: boolean }
export interface VoiceNow extends VoiceOption, VoiceReady {}

export async function voiceNow(m: ModelEntry, pressed: ApprovalLine[], all?: Map<string, Service>): Promise<VoiceNow | undefined> {
  const v = m.meta.voice;
  if (v === undefined) return undefined;
  if (voiceProblems(v).length) return { key: 'now', name: 'A voice that cannot be read', service: '', settings: [], use: false, why: 'What was written down of this voice cannot be read.' };
  const now = await held(m, v, 'now', all ?? (await services()));
  const mine = pressed.filter((c) => c.model === m.meta.id);
  const last = mine.at(-1);
  if (now.refused) return { ...now, use: false, why: now.refused };
  if (!last) return { ...now, use: false, noClick: true, why: 'The app has no click of yours for this voice.' };
  if (last.voice !== now.of) return { ...now, use: false, noClick: true, why: 'This is not the voice you chose last with your own click.' };
  return { ...now, use: true };
}

// ---- What can be chosen instead

export interface VoiceRound { round: string; options: VoiceOption[] }
/** A model's voice as its page shows it: the one it has, the voices made for it, and the ones it had. */
export interface WorkshopVoice {
  now?: VoiceNow;
  /** The newest round first. */
  rounds: VoiceRound[];
  /** The latest first. */
  earlier: VoiceOption[];
  /** Voices were asked for, and neither a price nor a voice of that round is there yet. */
  asked?: { round: string; at: string };
  /** The newest round landed after the owner last chose a voice: how many of it can be chosen. */
  ready?: { round: string; n: number };
  /** What six new voices cost at most, €. */
  six?: number;
  /** Why no voices can be made for it now, in plain words. */
  blocked?: string;
}

/** The candidates of the bench's voice rounds, as they were recorded. */
async function candidates(m: ModelEntry, all: Map<string, Service>): Promise<(Found & { round: string })[]> {
  const bench = path.join(m.dir, 'bench');
  const said = (await ownFile(m.dir, 'bench/voices/options.json')) ? await readJson(path.join(bench, 'voices', 'options.json')) : undefined;
  const list = obj(obj(said).C01).options;
  const inOptions = (rel: unknown): string | undefined => (typeof rel === 'string' && /^voices\/options\/[^/\\]+$/.test(rel) ? `bench/${rel}` : undefined);
  return Promise.all((Array.isArray(list) ? list.map(obj) : []).filter((o) => Number.isInteger(o.option)).map(async (o) => {
    const fal = obj(o.fal);
    const round = String(o.round ?? '');
    const key = `option:${String(o.option)}`;
    const n = Number(o.option);
    const rel = inOptions(o.file);
    const preview = await recording(m.dir, rel);
    const play = rel && preview ? fileUrl(m.meta.id, rel, preview.sum) : undefined;
    if (o.kind !== 'fal' || typeof fal.endpoint !== 'string' || typeof fal.voice !== 'string') {
      return { round, option: { key, n, name: 'A Higgsfield voice', service: '', settings: [], play, refused: 'This voice is not on fal.ai, where Blender films speak.' } };
    }
    const voice = fal.voice;
    const [copied, cloned] = await Promise.all([voice.startsWith('ref:') ? inOptions(voice.slice(4)) : undefined, inOptions(fal.clone_of)].map((f) => recording(m.dir, f)));
    const found = offered(key, { endpoint: fal.endpoint, voice, settings: obj(fal.settings), copied, cloned, hz: o.f0, seconds: o.seconds, source: `Workshop voice round ${round}, option ${String(o.option)}` }, preview, play, all);
    return { round, ...found, option: { ...found.option, n } };
  }));
}

/** The settings written into a library voice's note, as "stability=0.5": only those its service takes. */
export function settingsIn(note: string, allowed: string[]): Record<string, VoiceSetting> {
  return Object.fromEntries([...note.matchAll(/(?<![\w.])([a-z_]+(?:\.[a-z_]+)*)=("[^"]*"|[^\s,;"]+)/g)].filter(([, k]) => allowed.includes(k)).map(([, k, raw]) => {
    let v: unknown = raw;
    try { v = JSON.parse(raw); } catch { /* plain words */ }
    return [k, plain(v) ? v : raw];
  }));
}

const FAL_VOICE = /^fal:([^#]+)#(.+)$/;
async function fromLibrary(entry: LibraryMeta, dir: string, all: Map<string, Service>): Promise<Found> {
  const v = entry.voice;
  const file = entry.files.find((f) => f.role === 'preview')?.file;
  const preview = file && path.basename(file) === file ? await recording(dir, file) : undefined;
  const play = preview && `/api/library/file/voice/${encodeURIComponent(entry.id)}/${encodeURIComponent(file!)}`;
  const key = `library:${entry.id}`;
  const film = entry.film?.title;
  const fal = FAL_VOICE.exec(v?.voiceId ?? '');
  if (!fal) {
    const refused = v?.voiceIdKind === 'deleted voice' ? 'This voice was deleted from Higgsfield.'
      : all.size && [...all.values()].some((s) => s.label === v?.model) ? 'Only its recording is in the library, not the voice behind it.'
        : 'This voice is on Higgsfield, and Blender films speak on fal.ai.';
    return { option: { key, film, name: entry.name, service: '', settings: [], hz: v?.hz, seconds: v?.seconds, play, refused } };
  }
  const settings = v?.settings ?? settingsIn(v?.note ?? '', all.get(fal[1])?.settings ?? []);
  const found = offered(key, { endpoint: fal[1], voice: fal[2], settings, hz: v?.hz, seconds: v?.seconds, known: entry.name, source: `library: ${entry.name}${film ? ` · ${film.replace(/·/g, '-')}` : ''}` }, preview, play, all);
  return { ...found, option: { ...found.option, film } };
}

/** The library's voices, the ones that may be a default first. */
export async function libraryVoices(m: ModelEntry): Promise<VoiceOption[]> {
  const all = await services();
  const now = await voiceNow(m, await voiceClicks(), all);
  const items = (await listLibrary()).items.filter((i) => i.kind === 'voice');
  const found = await Promise.all(items.map(async (i) => { const e = await getEntry('voice', i.id); return e && (await fromLibrary(e.meta, e.dir, all).then((f) => f.option, (): VoiceOption => ({ key: `library:${i.id}`, name: i.name ?? i.id, service: '', settings: [], refused: 'Its entry in the library cannot be read.' }))); }));
  return found.filter((o): o is VoiceOption => !!o).map((o) => (now?.use && o.of === now.of ? { ...o, current: true as const } : o)).sort((a, b) => Number(!!a.refused) - Number(!!b.refused));
}

export async function voiceView(m: ModelEntry, pressed: ApprovalLine[]): Promise<WorkshopVoice> {
  const all = await services();
  const now = await voiceNow(m, pressed, all);
  const mark = (o: VoiceOption): VoiceOption => (now?.use && o.of === now.of ? { ...o, current: true } : o);
  const made = await candidates(m, all);
  const rounds = [...new Set(made.map((c) => c.round))].reverse().map((round) => ({ round, options: made.filter((c) => c.round === round).map((c) => mark(c.option)) }));
  const before = Array.isArray(m.meta.voices) ? m.meta.voices : [];
  const earlier = (await Promise.all(before.map(async (v, i) => (voiceProblems(v).length ? undefined : mark(await held(m, v, `earlier:${i}`, all)))))).filter((o): o is VoiceOption => !!o).reverse();
  const keeps = await pageKeeps(m);
  const [blocked, asked, ready] = [await noRound(m), await askedFor(m, keeps), now?.use && keeps.heard === made.at(-1)?.round ? undefined : await landed(m, made, pressed)];
  const six = sixCost(all);
  return { ...(now ? { now } : {}), rounds, earlier, ...(asked ? { asked } : {}), ...(ready ? { ready } : {}), ...(six ? { six } : {}), ...(blocked ? { blocked } : {}) };
}

/** What the app keeps of the page's voices, beside the round's own files: when the owner last asked for a round, and the
 *  last round they went to hear while they had a default already. */
const PAGE = 'bench/voices/page.json';
interface PageKeeps { asked?: { round: string; at: string }; heard?: string }
async function pageKeeps(m: ModelEntry): Promise<PageKeeps> {
  if (!(await ownFile(m.dir, PAGE))) return {};
  const x = obj(await readJson(path.join(m.dir, PAGE)));
  const { round, at } = obj(x.asked);
  return {
    ...(typeof round === 'string' && typeof at === 'string' && !Number.isNaN(Date.parse(at)) ? { asked: { round, at } } : {}),
    ...(typeof x.heard === 'string' ? { heard: x.heard } : {}),
  };
}
export async function keepOnPage(m: ModelEntry, more: PageKeeps, w: Writer): Promise<void> {
  const file = path.join(m.dir, PAGE);
  const text = `${JSON.stringify({ about: 'What the app keeps of this character\'s voices for its Workshop page.', ...(await pageKeeps(m)), ...more }, null, 1)}\n`;
  if (await ownFile(m.dir, PAGE)) await w.replaceWhole(file, await fs.readFile(file, 'utf8'), text);
  else await w.writeNew(file, text);
}
/** The ask, while nothing has come of it: the round's quote (voices/fal/) or its voices end it. */
const askedFor = async (m: ModelEntry, { asked }: PageKeeps): Promise<PageKeeps['asked']> => (asked && numberOf(await nextRound(m)) <= numberOf(asked.round) ? asked : undefined);
/** The newest round, when a voice of it landed after the owner's last choice (or before any). */
async function landed(m: ModelEntry, made: (Found & { round: string })[], pressed: ApprovalLine[]): Promise<{ round: string; n: number } | undefined> {
  const round = made.at(-1)?.round;
  const can = made.filter((c) => c.round === round && c.next);
  if (round === undefined || !can.length) return undefined;
  const at = Math.max(...await Promise.all(can.map((c) => fs.stat(c.next!.preview.file).then((s) => s.mtimeMs, () => 0))));
  const chose = pressed.filter((c) => c.model === m.meta.id).at(-1)?.at;
  return chose && Date.parse(chose) >= at ? undefined : { round, n: can.length };
}

/** Why no voice round can be asked for: its bench is not there, or fal.ai has no key. */
export async function noRound(m: ModelEntry): Promise<string | undefined> {
  if (!(await ownFile(m.dir, 'bench/voices/spec.py'))) return 'Voices are made in the character’s working folder, and it has none yet. Alma makes it with the first round.';
  if (!falSettings().keySet) return 'New voices are made on fal.ai, and no fal.ai key is set. Settings, Services says how to set it.';
  return undefined;
}
const numberOf = (round: unknown): number => Number(/^r?(\d+)$/.exec(String(round))?.[1] ?? 0);
/** What the next round is called: r1, r2 … after every one there is, quoted ones too (voices/fal/<QID>.plan.json). */
export async function nextRound(m: ModelEntry): Promise<string> {
  const voices = path.join(m.dir, 'bench', 'voices');
  const options = obj(obj(await readJson(path.join(voices, 'options.json'))).C01).options;
  const quoted = (await fs.readdir(path.join(voices, 'fal')).catch(() => [] as string[])).filter((n) => n.endsWith('.plan.json'));
  const plans = await Promise.all(quoted.map((n) => readJson(path.join(voices, 'fal', n))));
  const rounds = [...(Array.isArray(options) ? options : []), ...plans].map((o) => numberOf(obj(o).round));
  return `r${1 + Math.max(0, ...rounds)}`;
}

/** The voice a press names, as it is now: what setVoice takes, and its sum. */
export async function voiceChosen(m: ModelEntry, key: string): Promise<{ of?: string; refused?: string; option?: number; next?: NewVoice | { earlier: string } } | undefined> {
  const all = await services();
  const [kind, name] = [key.slice(0, key.indexOf(':')), key.slice(key.indexOf(':') + 1)];
  if (kind === 'option') {
    const c = (await candidates(m, all)).find((x) => x.option.key === key);
    return c && { of: c.option.of, refused: c.option.refused, next: c.next, option: Number(name) };
  }
  if (kind === 'library') {
    const e = await getEntry('voice', name);
    const c = e && (await fromLibrary(e.meta, e.dir, all));
    return c && { of: c.option.of, refused: c.option.refused, next: c.next };
  }
  const i = kind === 'earlier' ? Number(name) : NaN;
  const v = key === 'now' ? m.meta.voice : m.meta.voices?.[i];
  if (!v || voiceProblems(v).length) return undefined;
  const o = await held(m, v, key, all);
  return { of: o.of, refused: o.refused, ...(key === 'now' ? {} : { next: { earlier: v.preview } }) };
}

// ---- A default voice in a film

/** Gives a film a model's default voice as its pick for one character: the voice's recordings copied into the film's
 *  voices/options/ as a library voice's are (fal_tts.py LIBRARY_COPY), and the row in voices/cast.json that its tools speak
 *  from, whichever of the three kinds of voice it is. The voice the character had goes to the row's `history`, as pick.py
 *  keeps it. `at` is the default's own, so that a newer default can be told from it. Nothing is overwritten, and nothing of
 *  the model is changed. For the model's own bench, and for casting (#39), once castReady says `voice.use`. */
export async function giveVoice(film: { dir: string; cid: string; slug: string; name: string }, m: Pick<ModelEntry, 'dir' | 'meta'>, w: Writer, v?: number): Promise<void> {
  const voice = m.meta.voice;
  if (!voice || voiceProblems(voice).length) throw new ModelRefused(`${m.meta.id} has no default voice that can be read`);
  const bring = async (rel: string): Promise<string> => {
    const from = await recording(m.dir, rel);
    if (!from) throw new ModelRefused(`${rel} of ${m.meta.id} is not there`);
    const to = `voices/options/${film.cid}-${film.slug}-library-${path.basename(rel).toLowerCase()}`;
    const there = path.join(film.dir, to);
    if (!(await isFile(there))) await w.copyNew(from.file, there, `the default voice of the library model ${m.meta.id}`);
    if ((await sumOf(there)) !== from.sum) throw new ModelRefused(`${to} is there already, and is another recording`);
    return to;
  };
  const { endpoint, voice: name, settings, clone_of } = voice.fal;
  const preview = await bring(voice.preview);
  const said = name.startsWith('ref:') ? `ref:${await bring(name.slice(4))}` : name;
  const fal = { endpoint, voice: said, settings, ...(clone_of ? { clone_of: await bring(clone_of) } : {}) };
  const file = path.join(film.dir, 'voices', 'cast.json');
  const before = (await isFile(file)) ? await fs.readFile(file, 'utf8') : undefined;
  const cast = before === undefined ? {} : (JSON.parse(before) as Loose);
  const { history, ...was } = obj(cast[film.cid]);
  const kept = Object.fromEntries(['voice_id', 'voice_type', 'source', 'preview', 'note', 'fal'].filter((k) => k in was).map((k) => [k, was[k]]));
  const row = {
    name: film.name, voice_id: falId(endpoint, said), voice_type: 'fal', source: `library: model ${m.meta.id}${v ? ` v${v}` : ''}, its default voice`, preview, model: voice.model, fal, at: voice.at,
    ...(Object.keys(kept).length ? { history: [...(Array.isArray(history) ? history : []), kept] } : {}),
  };
  const text = `${JSON.stringify({ ...cast, [film.cid]: row }, null, 1)}\n`;
  try {
    if (before === undefined) await w.writeNew(file, text, `${film.cid}: the default voice of ${m.meta.id}`);
    else await w.replaceWhole(file, before, text, `${film.cid}: the default voice of ${m.meta.id}`);
  } catch (e) {
    throw e instanceof WriteRefused ? new ModelRefused(e.message) : e;
  }
}
