// Starting a film from the Idea page: the flow's own new_film.py makes
// the folder and adds it to films.txt, the write goes into harness/writes.log, the registry is rebuilt, and the
// film's Alma gets her first message. The harness writes nothing else in the film folder itself, except the files
// attached with the idea: they wait in harness/uploads/.new/<form id>/ and are copied into the new film's
// refs/ through its Writer, and Alma's first message names each. A film sent with no title is named from
// its idea before anything is made (filmTitle.ts), and Alma's first message says so.
import { placeOnForNewFilm } from '../edit/placeSettings';
import { execFile } from 'node:child_process';
import { promises as fs } from 'node:fs';
import path from 'node:path';
import { harnessConfig, pythonBin } from '../config';
import { childEnv } from '../childEnv';
import { getRegistry, invalidateRegistry, type FilmRefX } from '../films/registry';
import type { AlmaModel } from '../types';
import { isAlmaModel, setAlmaModel } from '../claude/model';
import { CODE_RE, RATIOS, RESERVED_SLUGS, codeOf, setupLine, slugOf, SETUP_DEFAULTS, type NewFilmSetup, type Ratio } from '@/lib/newFilm';
import { PROJECT_MAX, projectAs, projectName, projectTooLong, projectsOf } from '@/lib/project';
import { defuse } from '@/lib/defuse';
import { flowNoteOf } from '@/lib/flow-version';
import { liveFlowSync } from '../flow';
import { namesBlenderAtAll } from '@/lib/video';
import { RECIPES } from '../recipes';
import { DRIVE_MISSING, driveConnected, showPathFor } from './film';
import { Writer } from './writes';
import { adoptPending, missingPending, pendingThread, type Adopted } from '../uploads';
import { isNoTitle, makeTitle, uniqueTitle } from './filmTitle';

export class NewFilmError extends Error {
  constructor(message: string, readonly status = 400) {
    super(message);
  }
}

export interface NewFilmInput {
  /** '' when the form was sent with no title (or only its placeholder): startFilm makes one from the idea. */
  title: string;
  idea: string;
  ratio: Ratio;
  /** '' with no title and no code typed: made from the title startFilm makes. */
  code: string;
  budgetCredits: number | null;
  /** The project the film belongs to (lib/project.ts); absent: none. */
  project?: string;
  voices?: string;
  elements?: string;
  upscale?: string;
  /** The model the new film's Alma starts on ('' or absent: Claude Code's own setting). */
  model?: AlmaModel;
  /** The files attached with the idea: the form's id and the kept names in harness/uploads/.new/<id>/. */
  pending?: { id: string; files: string[] };
}

export interface NewFilmResult {
  slug: string;
  title: string;
  /** The title was made from the idea (the form was sent without one). */
  titleMade?: boolean;
  code: string;
  cmd: string;                  // the command as the flow writes it (paths relative to the film repo)
  output: string;               // new_film.py's stdout (and stderr, when it wrote any)
  film?: FilmRefX;              // the registry entry, for the sidebar
  message: string;              // what Alma was sent
  attached?: Adopted;           // the files attached with the idea: copied into refs/, or not and where they still are
}

export interface TakenNames {
  drive: 'connected' | 'not connected';
  /** The film repo's films folder exists (the assets link resolves). */
  filmsDir: boolean;
  slugs: string[];
  codes: { code: string; film: string }[];
}

const filmsDirOf = (repo: string): string => path.join(repo, 'assets', 'films');

/** Every folder under assets/films and every short code an earlier film uses: brief.md's "- Code:" line,
 *  higgsfield.json's code, and the prefix of its element names in elements.json (The Lighthouse's TL-). */
export async function takenNames(repo = harnessConfig().filmRepo): Promise<TakenNames> {
  const drive = (await driveConnected()) ? 'connected' : 'not connected';
  const out: TakenNames = { drive, filmsDir: false, slugs: [], codes: [] };
  if (drive !== 'connected') return out;
  let names: string[];
  try {
    names = (await fs.readdir(filmsDirOf(repo), { withFileTypes: true })).filter((e) => e.isDirectory() || e.isSymbolicLink()).map((e) => e.name);
    out.filmsDir = true;
  } catch {
    return out;
  }
  out.slugs = names.sort();
  const seen = new Set<string>();
  const add = (code: string | undefined, film: string) => {
    if (!code || !CODE_RE.test(code) || seen.has(code)) return;
    seen.add(code);
    out.codes.push({ code, film });
  };
  await Promise.all(names.map(async (slug) => {
    const dir = path.join(filmsDirOf(repo), slug);
    const read = (rel: string) => fs.readFile(path.join(dir, rel), 'utf8').catch(() => '');
    const [brief, hf, el] = await Promise.all([read('brief.md'), read('higgsfield.json'), read('elements.json')]);
    add(/^- Code: ([A-Z0-9]{2,6})\b/m.exec(brief)?.[1], slug);
    add(/"code":\s*"([A-Z0-9]{2,6})"/.exec(hf)?.[1], slug);
    add(/"name":\s*"([A-Z0-9]{2,6})-/.exec(el)?.[1], slug);
  }));
  out.codes.sort((a, b) => a.code.localeCompare(b.code));
  return out;
}

/** Checks a POST body; throws NewFilmError(400) with the first problem. */
export function parseNewFilm(body: Record<string, unknown>): NewFilmInput {
  const str = (v: unknown) => (typeof v === 'string' ? v.trim() : '');
  // no title, or only a stand-in for one: startFilm names the film from its idea
  const typed = str(body.title).replace(/\s+/g, ' ');
  const title = isNoTitle(typed) ? '' : typed;
  if (title.length > 120) throw new NewFilmError('the title is longer than 120 characters');
  if (title.includes('/')) throw new NewFilmError('the title cannot hold "/": it names the final-cuts folder');
  const idea = typeof body.idea === 'string' ? body.idea.replace(/\r\n/g, '\n').trim() : '';
  if (idea.length > 50_000) throw new NewFilmError('the idea is longer than 50,000 characters; give Alma a file instead');
  const ratio = str(body.ratio) as Ratio;
  if (!RATIOS.includes(ratio)) throw new NewFilmError('ratio must be 9:16 or 16:9');
  const code = str(body.code).toUpperCase();
  if (!(code === '' && !title) && !CODE_RE.test(code)) throw new NewFilmError('the code must be 2 to 6 capitals or digits');
  let budgetCredits: number | null = null;
  if (body.budgetCredits !== undefined && body.budgetCredits !== null && body.budgetCredits !== '') {
    const n = Number(body.budgetCredits);
    if (!Number.isInteger(n) || n < 1 || n > 1_000_000) throw new NewFilmError('the budget must be a whole number of credits');
    budgetCredits = n;
  }
  const project = projectName(str(body.project));
  if (projectTooLong(project)) throw new NewFilmError(`the project is longer than ${PROJECT_MAX} characters`);
  const opt = (v: unknown, max = 120) => {
    const s = str(v).replace(/\s+/g, ' ');
    return s ? s.slice(0, max) : undefined;
  };
  let pending: NewFilmInput['pending'];
  if (body.attachments !== undefined && body.attachments !== null) {
    const files = body.attachments;
    if (!Array.isArray(files) || files.length > 50 || !files.every((f) => typeof f === 'string' && /^[A-Za-z0-9][A-Za-z0-9._-]{0,120}$/.test(f) && !f.includes('..'))) {
      throw new NewFilmError('the attached files are not names the harness kept');
    }
    if (files.length) {
      const id = typeof body.pending === 'string' ? body.pending : '';
      if (!pendingThread(id)) throw new NewFilmError('bad form id for the attached files');
      pending = { id, files: [...new Set(files as string[])] };
    }
  }
  return { title, idea, ratio, code, budgetCredits, project: project || undefined, voices: opt(body.voices), elements: opt(body.elements), upscale: opt(body.upscale), model: isAlmaModel(body.model) ? body.model : undefined, pending };
}

const filesWord = (n: number) => (n === 1 ? 'a file' : `${n} files`);

/** The part of Alma's first message about the files attached with the idea ('' without any). */
export function attachedLines(slug: string, repo: string, a: Adopted | undefined): string {
  if (!a || (!a.moved.length && !a.failed.length)) return '';
  const shown = (p: string) => path.relative(repo, p) || p;
  const out: string[] = [];
  const n = a.moved.length;
  if (n) out.push(`The user attached ${filesWord(n)} with the idea, now in the film folder: ${a.moved.map((m) => shown(m.to)).join(', ')}. Read ${n === 1 ? 'it' : 'them'} before writing the story.`);
  const k = a.failed.length;
  if (k) out.push(`${k === 1 ? 'A file' : `${k} files`} attached with the idea could not be copied into assets/films/${slug}/refs/ and ${k === 1 ? 'is' : 'are'} still where the harness kept ${k === 1 ? 'it' : 'them'}: ${a.failed.map((f) => `${f.at || f.file} (${f.error})`).join(', ')}. Read ${k === 1 ? 'it' : 'them'} there before writing the story, and copy ${k === 1 ? 'it' : 'them'} into refs/.`);
  return out.join(' ') + '\n\n';
}

/** Alma's first message: everything after the harness's own tag is defused (the title, the idea and the setup are the user's words). */
export function firstMessage(slug: string, title: string, setup: NewFilmSetup, idea: string, output: string, attached = '', titleMade = false): string {
  const v = liveFlowSync().version;
  const named = titleMade ? `The user left the title empty, so the harness made this one from the idea; say it back to the user first, so they can change it early. ` : '';
  return `<harness-action kind="new-film" slug="${slug}"/> ` + defuse(
    `A new film: ${title}. ${named}The folder was made with new_film.py (output below). Start stage 1 with the studio-film skill (the one in this studio's .claude/skills; never a skill named plain film), which loads the card (flow/${flowNoteOf(v, 'Card')}.md) and the index (flow/Film Flow v${v}.md) and nothing more; then the setup and story row of the index and ${flowNoteOf(v, '1 Setup and story')}, by the section each step needs; the story comes first, as story/v1.md, for the user to read and edit before any script. ` +
    (namesBlenderAtAll(idea) ? `The idea names Blender. If the user wants the film made in the program Blender, in any language, read ${RECIPES.blender} first and do its step 1 before anything else, no Higgsfield project or balance. If it is a kitchen blender, or they say not Blender, go on as usual. ` : '') +
    `Setup defaults are taken at face value: ${setupLine(setup)}. The idea, in the user's words:\n\n` +
    `${idea || '(the user gave no idea text yet)'}\n\n${attached}${output}`);
}

/** One run of a studio tool, its output kept (the Workshop's model.py too). `env`: more for its environment. */
export function runTool(cmd: string, args: string[], cwd: string, env: Record<string, string> = {}): Promise<{ code: number | null; signal: NodeJS.Signals | null; stdout: string; stderr: string }> {
  return new Promise((resolve) => {
    execFile(cmd, args, { cwd, env: childEnv({ PYTHONDONTWRITEBYTECODE: '1', ...env }), maxBuffer: 1 << 20 }, (err, stdout, stderr) => {
      const e = err as (Error & { code?: unknown; signal?: NodeJS.Signals | null }) | null;
      resolve({ code: e ? (typeof e.code === 'number' ? e.code : 1) : 0, signal: e?.signal ?? null, stdout: String(stdout), stderr: String(stderr) });
    });
  });
}

const q = (s: string) => (/^[\w./:+-]+$/.test(s) ? s : `"${s.replace(/(["\\$`])/g, '\\$1')}"`);

/** One film at a time per slug: a double press never runs new_film.py twice. */
const g = globalThis as unknown as { __newFilmsInFlight?: Set<string> };
const inFlight: Set<string> = (g.__newFilmsInFlight ??= new Set());

export async function startFilm(input: NewFilmInput, opts: { repo?: string } = {}): Promise<NewFilmResult> {
  const repo = opts.repo ?? harnessConfig().filmRepo;
  if (!(await driveConnected())) throw new NewFilmError(DRIVE_MISSING, 503);
  const filmsDir = filmsDirOf(repo);
  try {
    if (!(await fs.stat(filmsDir)).isDirectory()) throw new Error();
  } catch {
    throw new NewFilmError('assets/films is missing from the studio folder (run ./setup.sh)', 503);
  }

  // no title given: one is made from the idea now, before the folder, the code and everything named after them
  let title = input.title;
  let code = input.code;
  let taken: TakenNames | undefined;
  const titleMade = !title;
  if (titleMade) {
    const made = await makeTitle({ idea: input.idea, files: input.pending?.files.map((f) => f.replace(/^\d{8}-\d{6}-/, '')) ?? [] });
    // a name that is taken (a folder that exists or is being made, or one the harness uses) gets a number, never a refusal
    const exists = new Set((await fs.readdir(filmsDir).catch(() => [] as string[])));
    title = uniqueTitle(made.title, (t) => { const s = slugOf(t); return !s || RESERVED_SLUGS.has(s) || exists.has(s) || inFlight.has(s); });
    if (!code) {
      taken = await takenNames(repo);
      code = codeOf(title, taken.codes.map((c) => c.code));
    }
  }

  const slug = slugOf(title);
  if (!/^[a-z0-9][a-z0-9-]*$/.test(slug)) throw new NewFilmError('the title makes no folder name: it needs letters or digits');
  if (RESERVED_SLUGS.has(slug)) throw new NewFilmError(`"${slug}" is a name the harness uses itself; give the film another title`);
  const dir = path.join(filmsDir, slug);
  const shown = `assets/films/${slug}`;
  if (inFlight.has(slug)) throw new NewFilmError(`${shown} is being made right now`, 409);
  try {
    await fs.lstat(dir);
    throw new NewFilmError(`${shown} already exists; new_film.py never overwrites a film, so give this one another title`, 409);
  } catch (e) {
    if (e instanceof NewFilmError) throw e;
  }
  taken ??= await takenNames(repo);
  const owner = taken.codes.find((c) => c.code === code);
  if (owner) throw new NewFilmError(`the code ${code} is already ${owner.film}'s; pick another`, 409);
  // the files attached with the idea must all still be there: a film is not started without one of them
  const gone = input.pending ? await missingPending(input.pending.id, input.pending.files) : [];
  if (gone.length) throw new NewFilmError(`${gone.length === 1 ? 'A file' : `${gone.length} files`} attached with the idea ${gone.length === 1 ? 'is' : 'are'} no longer kept (a form waits a day): ${gone.join(', ')}. Remove ${gone.length === 1 ? 'it' : 'them'} and attach again`, 409);

  inFlight.add(slug);
  try {
    // exactly the flow's command (Flow v3 - 1 step 3): $PY $T/film/new_film.py $FILM --title … --code … --ratio … [--budget-credits N] [--project=…]
    const script = path.join(repo, 'tools', 'film', 'new_film.py');
    const args = [dir, '--title', title, '--code', code, '--ratio', input.ratio];
    if (input.budgetCredits) args.push('--budget-credits', String(input.budgetCredits));
    // one argument, so a name that starts with "-" is not read as an option; a project used before keeps its spelling
    if (input.project) args.push(`--project=${projectAs(input.project, projectsOf((await getRegistry()).films))}`);
    const py = pythonBin();
    const cmd = `${py === path.join(/*turbopackIgnore: true*/ repo, '.venv', 'bin', 'python') ? '.venv/bin/python' : py} tools/film/new_film.py ${shown} ${args.slice(1).map(q).join(' ')}`;
    const writer = new Writer(`new film ${slug}`, showPathFor(repo, dir));
    // macOS has no `timeout`: perl's alarm puts the 60 s limit on it
    const r = await runTool('perl', ['-e', 'alarm 60; exec @ARGV', py, script, ...args], repo);
    const output = [r.stdout.trim(), r.stderr.trim()].filter(Boolean).join('\n').slice(0, 8000);
    if (r.signal === 'SIGALRM') {
      await writer.ran(cmd, shown, 'stopped after 60 s');
      throw new NewFilmError('new_film.py did not finish within 60 s (macOS may be waiting on a permission prompt)', 504);
    }
    if (r.code !== 0) {
      await writer.ran(cmd, shown, `failed (exit ${r.code ?? r.signal}): ${output.split('\n').pop() ?? ''}`);
      throw new NewFilmError(`new_film.py refused: ${output || `exit ${r.code}`}`, r.code === 2 || r.code === 1 ? 422 : 500);
    }
    const made = /^\s*made: (.*)$/m.exec(r.stdout)?.[1] ?? '';
    await writer.ran(cmd, shown, `made ${made.split(', ').length} folders and files; films.txt: ${/^\s*(.*films\.txt.*)$/m.exec(r.stdout)?.[1] ?? '?'}`);

    // the cutting (placing) engine is on for every film made from here; a film the user turned off keeps its entry
    if (process.env.MOCK !== 'boards') await placeOnForNewFilm(slug);
    invalidateRegistry();
    const reg = await getRegistry(0);
    const film = reg.films.find((f) => f.slug === slug);

    const setup: NewFilmSetup = {
      ratio: input.ratio,
      code,
      budgetCredits: input.budgetCredits,
      voices: input.voices ?? SETUP_DEFAULTS.voices,
      elements: input.elements ?? SETUP_DEFAULTS.elements,
      upscale: input.upscale ?? SETUP_DEFAULTS.upscale,
    };
    // the files attached with the idea go into refs/ before Alma hears of them
    const attached = input.pending ? await adoptPending(input.pending.id, input.pending.files, path.join(dir, 'refs'), writer) : undefined;
    const message = firstMessage(slug, title, setup, input.idea, output, attachedLines(slug, repo, attached), titleMade);
    if (input.model) await setAlmaModel(slug, input.model);
    const { sendToAlma } = await import('../claude/thread');
    await sendToAlma(slug, message);

    return { slug, title, ...(titleMade ? { titleMade } : {}), code, cmd, output, film, message, attached };
  } finally {
    inFlight.delete(slug);
  }
}
