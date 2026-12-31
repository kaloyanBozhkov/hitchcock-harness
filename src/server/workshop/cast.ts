// "Cast from the Workshop" on a Blender film's Characters page (#39): which characters of the Workshop can go into the film
// and why another one can't, who in the film each could be, and the owner's press of Cast.
// - What may be cast is ready.ts's word (castReady: the owner's own click behind the approved version, its files as they
//   were), asked again at the press, and then model.py's own check of the library at that moment; never `castable` or
//   `approved`, which say only what meta.json says. The character's style must be the film's; a version of it with other
//   models (proportions, rig, face) takes the owner's yes (style.py fit).
// - A film in a universe (src/lib/universe.ts) is offered that one's characters first; the others can be cast all the same, by the
//   owner's own press, and none is put into the universe by it.
// - The work is one run of studio/tools/blender/model.py cast (cast_model.py says how): all of it, or the film is as it was.
//   The default voice goes in with it: giveVoice writes it into a folder of its own first, and the tool moves it in with
//   the rest. A voice the film chose for that character itself stays.
// - A cast that was cut off (the app or the Mac stopped) leaves a hidden folder, .cast-<name>.nosync, in the film: the next
//   look at this list has the tool finish it, when only the tidying up was left, or take it back.
// Nobody but the owner casts: the route wants a click (click.ts), and Alma's shell may not run the command
// (scripts/workshop-approve-hook.py).
import { promises as fs } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { defuse } from '@/lib/defuse';
import { latin } from '@/lib/latin';
import { universeOf } from '@/lib/universe';
import { filmVideo } from '@/lib/video';
import { filmTarget, type FilmTarget } from '../actions/film';
import { Writer } from '../actions/writes';
import { runTool } from '../actions/newFilm';
import { blenderHere, findBlender } from '../blenderSettings';
import { pythonBin, studioDir } from '../config';
import { readScript } from '../films/read/script';
import { GROUP_OF, idRowSilent } from '../films/read/cast';
import { Warnings } from '../films/util';
import { pokeFilm } from '../films/watcher';
import { getModel, handedInAs, isDiscarded, listModels, ModelRefused, type ModelEntry } from '../library/models';
import { readJson } from '../library/sources';
import { libraryId, libraryReachable, LibraryUnavailable } from '../library/store';
import { readUniverses } from '../library/universes';
import { castReady, type CastReady } from './ready';
import { giveVoice, voiceNow } from './voice';
import { voiceClicks } from './click';
import { frontPicture, modelStyles } from './view';

/** A character of the Workshop, as the film's page offers it. `cannot`: why it can't be cast into this film. */
export interface CastModel {
  id: string;
  name: string;
  style: string;
  /** The approved version, and one sum over its files: the press sends both back. */
  v?: number;
  files?: string;
  picture?: string;
  height?: number;
  cannot?: string;
  /** What to do about it is in the Workshop (approve a version); a style that differs can't be helped there. */
  mend?: true;
  /** Made in a version of the film's style whose models are others: the version, and what differs ("proportions"; none when that
   *  can't be told). It may be cast, and the press sends the version back as the owner's yes. */
  older?: { made: number; parts: string[]; newer?: true };
  /** It is not in the universe this film is in. */
  outside?: true;
  /** `there`: it has a voice, which can't be used. */
  voice: { name: string; words?: string; play?: string } | { why: string; there?: true };
}
/** Someone in the film a character can be cast as. */
export interface CastPerson {
  cid: string;
  name: string;
  /** The model they have now: its library id and version when it came from there, and its version in the film. */
  now?: { version: number; id?: string; v?: number; name?: string };
  /** The voice they have now: the film's own choice, which stays, or the default of an earlier character, which gives way. */
  voice?: 'own' | 'default';
  /** They have no lines, as the script says or as a group of extras has none: no voice is spoken of. */
  silent?: true;
  /** A group of extras: it takes no voice at all. */
  group?: true;
}
export interface Castables {
  models: CastModel[];
  people: CastPerson[];
  /** The universe this film is in; absent: in none. */
  universe?: { id: string; name: string };
  /** The id a new character gets. */
  free: string;
  /** Why nothing can be cast now, in plain words. */
  blocked?: string;
  /** A character is being cast into this film: who, since when. */
  busy?: { name: string; at: string };
  /** What became of a cast that was cut off, until the next one. */
  note?: string;
}

const CID = /^C\d+$/;
const FOLDER = /^(C\d+[a-z]?(?:-C\d+[a-z]?)*)-(.+)$/;
type Loose = Record<string, unknown>;
const obj = (v: unknown): Loose => (v && typeof v === 'object' && !Array.isArray(v) ? (v as Loose) : {});
const str = (v: unknown): string | undefined => (typeof v === 'string' && v.trim() ? v : undefined);
const num = (v: unknown): number | undefined => (typeof v === 'number' && Number.isFinite(v) ? v : undefined);

/** Casts at work, by film: one at a time in each (the tool's own lock holds across servers). On globalThis: every route
 *  bundle that loads this module sees the same. */
const G = globalThis as unknown as { __hhCasting?: Map<string, { name: string; at: string }>; __hhCastSettled?: Map<string, string> };
const casting = (G.__hhCasting ??= new Map());
/** What the tool said of a cast that was cut off, by film, until somebody is cast into it again. */
const settled = (G.__hhCastSettled ??= new Map());

const blenderFilm = async (slug: string): Promise<FilmTarget> => {
  const film = await filmTarget(slug);
  if (!film) throw new ModelRefused('no such film', 404);
  if (filmVideo(film).backend !== 'blender') throw new ModelRefused('This film is not made in Blender. Only a Blender film casts characters from the Workshop');
  return film;
};

interface StyleNow { id: string; version?: number; name: string }
/** The style the film is made in: its own frozen copy, else the one its brief names, as it is now. */
async function styleOf(film: FilmTarget): Promise<StyleNow | undefined> {
  const own = obj(await readJson(path.join(film.dir, 'blender', 'style.json')));
  const id = str(own.id) ?? filmVideo(film).style;
  if (!id) return undefined;
  const known = (await modelStyles()).find((s) => s.id === id);
  return { id, version: num(own.version) ?? known?.version, name: known?.name ?? str(own.name) ?? id };
}

async function voiceOf(m: ModelEntry, ready: CastReady): Promise<CastModel['voice']> {
  if (!ready.voice.use) {
    if (!ready.voice.value) return { why: 'It has no default voice yet.' };
    const chosen = (await voiceClicks()).some((c) => c.model === m.meta.id);
    return { there: true, why: !ready.voice.noClick ? `Its voice can’t be used: ${ready.voice.why ?? 'it can’t speak now.'}`
      : chosen ? 'Its voice changed since you chose it, so it stays behind. Choose it again in the Workshop to bring it.' : 'You haven’t chosen its voice with your own click, so it stays behind. Choose it in the Workshop to bring it.' };
  }
  const now = await voiceNow(m, await voiceClicks());
  return now ? { name: now.name, ...(now.words ? { words: now.words } : {}), ...(now.play ? { play: now.play } : {}) } : { why: 'It has no default voice yet.' };
}

type Fits = Record<string, { why: 'style' | 'version'; parts: string[] } | null>;
const fitted = new Map<string, Fits>();
/** Whether models made in these styles go into the film: the studio's word (style.py fits), which knows what of a style a
 *  model depends on. A new look alone changes nothing. Asked again when the film's own copy of its style changes. */
async function fitsOf(film: FilmTarget, now: StyleNow | undefined, models: ModelEntry[]): Promise<Fits> {
  const refs = [...new Set(models.flatMap((m) => { const s = obj(m.versions.find((x) => x.v === m.approved)?.record?.style); return now && s.id === now.id && num(s.version) !== now.version ? [`${String(s.id)}@${String(s.version)}`] : []; }))].sort();
  if (!refs.length) return {};
  const at = (await fs.stat(path.join(film.dir, 'blender', 'style.json')).catch(() => undefined))?.mtimeMs ?? 0;
  const key = JSON.stringify([film.dir, at, now, refs]);
  const had = fitted.get(key);
  if (had) return had;
  const r = await runTool(pythonBin(), [path.join(studioDir(), 'tools', 'blender', 'style.py'), 'fits', '--film', film.dir, '--json', ...refs], studioDir());
  // a tool that cannot say leaves it to the owner, as a version nobody knows is
  const said = r.code === 0 ? (JSON.parse(r.stdout) as Fits) : Object.fromEntries(refs.map((x) => [x, { why: 'version' as const, parts: [] }]));
  if (fitted.size > 200) fitted.clear();
  if (r.code === 0) fitted.set(key, said);
  return said;
}

/** What stands between a character and this film, in plain words; undefined when nothing does. */
function against(m: ModelEntry, ready: CastReady, film: StyleNow | undefined, names: Map<string, string>, fits: Fits): Pick<CastModel, 'cannot' | 'mend' | 'older'> {
  const named = (id: unknown) => names.get(String(id)) ?? String(id);
  if (film && m.meta.style !== film.id) return { cannot: `It is made in the style ${named(m.meta.style)}, and this film is in ${film.name}.` };
  if (ready.v === null) return { cannot: 'No version of it is approved yet.', mend: true };
  // approving changed files again is refused (approveModel), so what mends those is a new version
  if (ready.changed) return { cannot: 'Its files changed after it was approved. Open it in the Workshop and ask for a new version.', mend: true };
  if (ready.noClick) return { cannot: `The app has no record that v${ready.v} was approved as it is now. Open it in the Workshop and approve it once more.`, mend: true };
  if (!ready.ready) return { cannot: `Not ready: ${ready.why}.`, mend: true };
  const made = obj(m.versions.find((x) => x.v === ready.v)?.record?.style);
  if (!film) return { cannot: 'This film has no style yet, so nobody can tell whether it fits. Ask Alma to set the film’s style.' };
  const f = fits[`${String(made.id)}@${String(made.version)}`];
  if (f?.why === 'style') return { cannot: `It is made in the style ${named(made.id)}, and this film is in ${film.name}.` };
  return f ? { older: { made: num(made.version) ?? 0, parts: f.parts, ...((num(made.version) ?? 0) > (film.version ?? 0) ? { newer: true as const } : {}) } } : {};
}

const plannedAs = (plan: unknown, tag: string): unknown => Object.entries(obj(obj(plan).cast)).find(([t]) => t.toUpperCase() === tag)?.[1];
/** The film's people: those of its script, and those with a folder. A look (C01b) is its person's. */
async function peopleOf(film: FilmTarget): Promise<{ people: CastPerson[]; free: string }> {
  const [script, folders, cast, voices, plan] = await Promise.all([
    readScript({ dir: film.dir, warn: new Warnings() }), fs.readdir(path.join(film.dir, 'cast')).catch(() => [] as string[]),
    readJson(path.join(film.dir, 'blender', 'cast.json')), readJson(path.join(film.dir, 'voices', 'cast.json')),
    readJson(path.join(film.dir, 'previz', 'film.json')),
  ]);
  const names = new Map<string, string>();
  for (const f of folders) { const m = FOLDER.exec(f); if (m && CID.test(m[1])) names.set(m[1], m[2].replace(/-/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())); }
  // a character cast as someone new is known by the plan's name until the script has them (their folder is in plain letters)
  for (const [tag, p] of Object.entries(obj(obj(cast).cast))) { const cid = String(obj(p).cid); const name = str(obj(plannedAs(plan, tag)).name); if (names.has(cid) && name) names.set(cid, name); }
  for (const [cid, row] of Object.entries(obj(voices))) if (names.has(cid) && str(obj(row).name)) names.set(cid, str(obj(row).name)!);
  for (const [cid, name] of script?.names ?? []) if (CID.test(cid)) names.set(cid, name.replace(/\s*\((?:no lines|silent|non-speaking)\)\s*$/i, '').trim() || cid);
  const pins = Object.values(obj(obj(cast).cast)).map(obj);
  const models = new Map<string, string>();
  for (const id of new Set(pins.map((p) => /^library:(.+)@v\d+$/.exec(str(p.from) ?? '')?.[1]))) if (id) models.set(id, (await getModel(id))?.meta.name ?? id);
  const groups = new Set(folders.map((f) => GROUP_OF.exec(FOLDER.exec(f)?.[1] ?? '')?.[1]));
  const people = [...names].map(([cid, name]): CastPerson => {
    const pin = pins.find((p) => p.cid === cid);
    const from = /^library:(.+)@v(\d+)$/.exec(str(pin?.from) ?? '');
    const row = obj(obj(voices)[cid]);
    return {
      cid, name, ...(groups.has(cid) ? { group: true as const } : {}), ...(groups.has(cid) || idRowSilent(script?.markdown ?? '', cid) ? { silent: true as const } : {}),
      ...(num(pin?.version) ? { now: { version: num(pin?.version)!, ...(from ? { id: from[1], v: Number(from[2]), name: models.get(from[1]) } : {}) } } : {}),
      // a pick by its recording alone (pick.py's face and variant options, --preview) is a voice too, without an id, and so are
      // the owner's own recordings (voice_type own, #156)
      ...(row.voice_type === 'own' || str(row.voice_id) || str(row.preview) || Object.keys(obj(row.fal)).length ? { voice: row.voice_type !== 'own' && /^library: model /.test(str(row.source) ?? '') ? 'default' as const : 'own' as const } : {}),
    };
  }).sort((a, b) => a.cid.localeCompare(b.cid, undefined, { numeric: true }));
  const taken = [...names.keys(), ...folders.flatMap((f) => FOLDER.exec(f)?.[1].split('-') ?? []), ...Object.keys(obj(voices)), ...pins.map((p) => String(p.cid)), ...(script?.names.keys() ?? [])];
  const last = Math.max(0, ...taken.map((c) => Number(/^C(\d+)/.exec(c)?.[1] ?? 0)));
  return { people, free: `C${String(last + 1).padStart(2, '0')}` };
}

const model = path.join('tools', 'blender', 'model.py');
/** model.py cast, for as long as Blender may take (it waits its turn when others work); it takes itself back when stopped. */
const castTool = (args: string[], seconds: number) => runTool('perl', ['-e', `alarm ${seconds}; exec @ARGV`, pythonBin(), path.join(studioDir(), model), 'cast', ...args], studioDir(), { BLENDER_BIN: findBlender() });

/** A cast that was cut off, finished or taken back by the tool; returned: why it can't be now (another server is at work on it). */
async function settle(film: FilmTarget): Promise<string | undefined> {
  if (casting.has(film.slug) || !(await fs.readdir(film.dir)).some((n) => /^\.cast-.*\.nosync$/.test(n))) return undefined;
  const r = await castTool([film.dir, '--undo'], 60);
  if (r.code !== 0) return r.stderr.trim().replace(/^refused: /, '') || 'A cast that was cut off could not be settled';
  await new Writer('cast', film.show).ran(`${model} cast --undo`, film.show(film.dir), r.stdout.trim().replace(/\n/g, ' '));
  // finished or taken back, Alma was told nothing: a look at a page starts no work of hers
  if (/^The cast of /m.test(r.stdout)) settled.set(film.slug, `${r.stdout.trim().replace(/\n/g, ' ')}${/finished now/.test(r.stdout) ? ' Alma has not heard of it: tell her in the chat.' : ''}`);
  pokeFilm(film.slug);
  return undefined;
}

export async function castables(slug: string): Promise<Castables> {
  const film = await blenderFilm(slug);
  const stuck = await settle(film);
  const { people, free } = await peopleOf(film);
  const busy = casting.get(slug);
  if (!(await libraryReachable())) return { models: [], people, free, blocked: 'The library is not there right now, so its characters cannot be shown.' };
  const [style, styles] = [await styleOf(film), new Map((await modelStyles()).map((s) => [s.id, s.name]))];
  const mine = (await listModels()).filter((m) => m.meta.type === 'character' && !isDiscarded(m.meta));
  const fits = await fitsOf(film, style, mine);
  const universe = film.project ? universeOf(film.project, (await readUniverses()).universes) : undefined;
  const models = (await Promise.all(mine.map(async (m): Promise<CastModel | undefined> => {
    const ready = await castReady(m.meta.id);
    if (!ready) return undefined;
    const v = ready.v ?? undefined;
    const record = obj(m.versions.find((x) => x.v === v)?.record);
    const picture = await frontPicture(m, v ?? m.lockedThrough);
    const files = v === undefined ? undefined : handedInAs(m, v);
    return {
      id: m.meta.id, name: m.meta.name, style: styles.get(m.meta.style) ?? m.meta.style, ...(v ? { v } : {}), ...(files ? { files } : {}), ...(picture ? { picture } : {}),
      ...(num(record.height) ? { height: num(record.height) } : {}), ...against(m, ready, style, styles, fits), ...(universe && !universe.characters.includes(m.meta.id) ? { outside: true as const } : {}), voice: await voiceOf(m, ready),
    };
  }))).filter((m): m is CastModel => !!m).sort((a, b) => Number(!!a.cannot) - Number(!!b.cannot));
  const blocked = stuck ?? (blenderHere() ? undefined : 'Blender was not found on this computer, and the film’s copy of a character is made in it. Settings, Services says how to set it up.');
  return { models, people, ...(universe ? { universe: { id: universe.id, name: universe.name } } : {}), free, ...(blocked ? { blocked } : {}), ...(busy ? { busy } : {}), ...(settled.has(slug) ? { note: settled.get(slug) } : {}) };
}

// ---- The press

/** `added`: they are someone new, and `cid` is the id that was free when the page was read. */
export interface CastInput { film: string; cid: string; added?: boolean; name?: string; v: unknown; files: unknown; over?: unknown; madeIn?: unknown; heightWas?: unknown }
/** What was cast, for the page to say. `voice`: it came along, the one the person had stayed, or there is none to use. */
export interface CastDone {
  cid: string; name: string; model: string; v: number; version: number; height: number; over?: number;
  voice: 'came' | 'kept' | 'none'; voiceName?: string; /** Someone with no lines: no voice is needed. */ silent?: true; untold?: string;
}
/** Not cast yet: the film's plan has the character at another height, and the owner says whether it may change. */
export interface CastAsk { ask: 'height'; was: number; is: number }

/** The default voice in a folder of its own, as the tool takes it: the film's voices as they are now (was.json), and what
 *  giveVoice makes of them. */
async function stageVoice(film: FilmTarget, m: ModelEntry, who: { cid: string; name: string }, v: number): Promise<{ dir: string; w: Writer }> {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'hh-cast-voice-'));
  const was = await fs.readFile(path.join(film.dir, 'voices', 'cast.json'), 'utf8').catch(() => '');
  await fs.mkdir(path.join(dir, 'voices'));
  await fs.writeFile(path.join(dir, 'voices', 'was.json'), was);
  if (was) await fs.writeFile(path.join(dir, 'voices', 'cast.json'), was);
  // its lines go into the app's log once the film has the files, with the film's paths
  const w = new Writer('cast', (p) => film.show(path.join(film.dir, path.relative(dir, p))), false, path.join(dir, 'writes.log'));
  await giveVoice({ dir, cid: who.cid, slug: libraryId(latin(who.name)) || m.meta.id, name: who.name }, m, w, v);
  return { dir, w };
}

const said = (r: { stdout: string; stderr: string; signal: NodeJS.Signals | null }): string =>
  (r.signal ? 'It took too long and was stopped; the film is as it was. Try again.' : r.stderr.trim().split('\n').map((l) => l.replace(/^refused: /, '')).join(' ').slice(0, 600) || 'The tool stopped without a word');

/** Blender's own words on what went wrong, for who wants them (`details`). */
export class CastFailed extends ModelRefused {
  constructor(message: string, readonly details: string) { super(message); }
}

export async function castInto(id: string, input: CastInput): Promise<CastDone | CastAsk> {
  const film = await blenderFilm(input.film);
  const stuck = await settle(film);
  if (stuck) throw new ModelRefused(`Not cast. ${stuck}`);
  const m = await getModel(id);
  if (!m) { if (!(await libraryReachable())) throw new LibraryUnavailable(); throw new ModelRefused(`no such model: ${id}`, 404); }
  if (casting.has(film.slug)) throw new ModelRefused(`${casting.get(film.slug)!.name} is being cast into this film right now. Wait until that is done`);
  casting.set(film.slug, { name: m.meta.name, at: new Date().toISOString() });
  let staged: Awaited<ReturnType<typeof stageVoice>> | undefined;
  try {
    const { people, free } = await peopleOf(film);
    const person = people.find((p) => p.cid === input.cid);
    if (input.added && (person || input.cid !== free)) throw new ModelRefused(`Not cast. ${person ? `${person.name} joined this film meanwhile and has the id someone new would get` : 'This film’s people changed meanwhile'}. Press Cast again: the page has the next free one now`);
    if (!input.added && !person) throw new ModelRefused('Not cast. That person is not in this film any more. Look again');
    const name = (person?.name ?? (str(input.name) ?? m.meta.name)).replace(/\s+/g, ' ').trim().slice(0, 40);
    const ready = await castReady(id);
    if (!ready) throw new ModelRefused(`no such model: ${id}`, 404);
    const style = await styleOf(film);
    const no = against(m, ready, style, new Map((await modelStyles()).map((s) => [s.id, s.name])), await fitsOf(film, style, [m]));
    if (no.cannot) throw new ModelRefused(`Not cast. ${no.cannot}`);
    const { v } = ready;
    const files = v === null ? undefined : handedInAs(m, v);
    if (!ready.ready || v === null) throw new ModelRefused(`Not cast. Not ready: ${ready.why}`);
    if (v !== input.v || !files || files !== input.files) throw new ModelRefused(`Not cast. v${v} is the approved version now, and the page showed you another. Look again`);
    if (no.older && num(input.madeIn) !== no.older.made) throw new ModelRefused(`Not cast. It is made in version ${no.older.made} of this film’s style, and the page did not say so. Look again`);
    const comes = ready.voice.use && person?.voice !== 'own' && !person?.group;
    if (comes) staged = await stageVoice(film, m, { cid: input.cid, name }, v);
    const more = [...(num(input.over) ? ['--over', String(input.over)] : []), ...(no.older ? ['--made-in', String(no.older.made)] : []), ...(num(input.heightWas) ? ['--height-was', String(input.heightWas)] : []), ...(staged ? ['--voice', staged.dir] : [])];
    const r = await castTool([film.dir, input.cid, '--from', `library:${id}@v${v}`, `--name=${name}`, '--files', files, '--json', ...more], 900);
    const got = obj(((): unknown => { try { return JSON.parse(r.stdout.trim().split('\n').at(-1) ?? ''); } catch { return undefined; } })());
    if (got.ask === 'height') return { ask: 'height', was: num(got.was)!, is: num(got.is)! };
    const w = new Writer(`cast ${id} as ${input.cid}`, film.show);
    await w.ran(`${model} cast ${film.slug} ${input.cid} --from library:${id}@v${v}`, film.show(film.dir), r.code === 0 ? undefined : `not cast: ${said(r)}`);
    if (r.code !== 0) {
      const raw = /^Blender could not make the film's copy of the character: ([\s\S]+)$/.exec(said(r))?.[1];
      throw raw ? new CastFailed('Not cast. Blender could not make the copy. The film is as it was. Try again, or tell Alma', raw) : new ModelRefused(`Not cast. ${said(r).replace(/^./, (c) => c.toUpperCase())}`);
    }
    for (const x of staged?.w.records ?? []) if (x.op !== 'mkdir') await w.wrote(x.where, x.note);
    settled.delete(film.slug);
    pokeFilm(film.slug);
    const now = comes ? await voiceNow(m, await voiceClicks()) : undefined;
    const done: CastDone = {
      cid: input.cid, name, model: m.meta.name, v, version: num(got.version)!, height: num(got.height)!, ...(num(got.over) ? { over: num(got.over) } : {}),
      voice: comes ? 'came' : person?.voice ? 'kept' : 'none', ...(now ? { voiceName: now.name } : {}), ...(person?.silent ? { silent: true as const } : {}),
    };
    const untold = await tell(film, id, done, String(got.folder), (Array.isArray(got.tags) ? got.tags : []).join(', '), !person);
    return { ...done, ...(untold ? { untold } : {}) };
  } finally {
    casting.delete(film.slug);
    if (staged) await fs.rm(staged.dir, { recursive: true, force: true });
  }
}

/** The film's Alma hears of it: what is there now, and what is hers to do next. Why she did not, when she did not. */
async function tell(film: FilmTarget, id: string, d: CastDone, folder: string, tags: string, added: boolean): Promise<string | undefined> {
  const attrs = Object.entries({ kind: 'cast-model', model: d.model, name: d.name, target: d.cid }).map(([k, v]) => `${k}="${v.replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;')}"`).join(' ');
  const voice = d.silent && d.voice === 'none' ? 'They have no lines, so no voice is needed.' : d.voice === 'came' ? `Its default voice, ${d.voiceName ?? 'as chosen in the Workshop'}, came along and is picked in voices/cast.json: no voice round; the lines are recorded in it (fal_tts.py record quote), and any recorded in another voice again (record.py --changed).`
    : d.voice === 'kept' ? 'They keep the voice they had in this film.' : 'It brought no voice: a speaking character gets the film’s normal voice round.';
  const message = `<harness-action ${attrs}/> ${defuse(
    `The user cast ${d.model} (library model ${id}, v${d.v}) as ${d.name} (${d.cid}) on the Characters page. The app has done all of it: the film's own copy is ${folder}/model/v${d.version}/, blender/cast.json shows it under the previz tag ${tags}, and previz/film.json has it ${d.height} m tall. Name figures by that tag. ` +
    `${voice} It needs no face, clothing, sheet or video element. ${added ? `${d.cid} is new in this film: write ${d.name} into the script's ID table and the brief's cast when they are not there. ` : ''}` +
    `${d.over ? `It took the place of the model ${d.name} had (v${d.over}, still in the folder): boards, previz and takes made with that one show the earlier character, so say which there are and ask before any is made again. ` : ''}` +
    'Casting is the user\'s own press, never yours. Say in one or two lines what comes next for this film, and go on from there.')}`;
  try {
    const { sendToAlma } = await import('../claude/thread');
    await sendToAlma(film.slug, message);
    return undefined;
  } catch (e) {
    return e instanceof Error ? e.message : String(e);
  }
}
