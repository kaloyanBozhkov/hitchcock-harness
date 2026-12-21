// A take's word times from any source, all on this computer and free. The order of the sources is set in one place,
// wordSources(): the stt.json beside the take (written by the studio's tools/stt/transcribe.py, which runs Whisper) first,
// then the local model, cached under the harness's own folder (harness/words/<film>/<take folder>/, git-ignored), never
// beside the take. The local model is one of two, chosen by localEngine():
//   mlx      on a Mac with Apple Silicon where scripts/words-setup.sh was run: Parakeet TDT 0.6B v2 heard, wav2vec2
//            aligned (scripts/words/words.py), the faster and closer of the two;
//   whisper  anywhere else (or a Mac without the setup): the studio's own Whisper (tools/stt/whisper_words.py, small.en),
//            run through uv as transcribe.py runs it.
// Nothing is sent anywhere. The local model runs on demand in a queue of one (the computer also renders video): one job
// at a time, under `nice`, with a time limit, its process killed (by its own pid) when over. When neither model can run
// the local source gives nothing and says so once in the log; nothing else fails.
import { spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import { promises as fs, existsSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { claudeConfig } from '../claude/config';
import { onPath, studioDir } from '../config';
import { FFMPEG } from './probe';
import { childEnv } from '../childEnv';

// ------------------------------------------------------------------------------------------------ shapes

/** One entry of stt.json (`type` "word" or "audio_event"; "spacing" is never kept). */
export interface SttWord { text: string; start: number; end: number; type: string; logprob?: number }
export type WordSource = 'beside' | 'local';
export interface TakeWords {
  /** Every entry, in the stt.json shape. */
  words: SttWord[];
  source: WordSource;
  /** Who made them: the by-note of the file, else "Whisper" for a file beside the take, or the model's own note. */
  by: string;
  /** The file they were read from. */
  file: string;
}
export interface WordsOptions {
  /** Wait for the local model when nothing is cached (default true). False: give what is there now, and queue the
   *  local model in the background so the next ask finds it. */
  wait?: boolean;
  /** Run the local model at all (default true). False: read only. */
  run?: boolean;
}

// ------------------------------------------------------------------------------------------------ where things are

/** The MLX model's home: its Python env, the models, the ready mark (scripts/words-setup.sh). Outside the repo. */
export const wordsHome = (): string => process.env.HARNESS_WORDS_HOME || path.join(os.homedir(), 'Library', 'Application Support', 'hitchcock-harness', 'words');
/** The cache of local word times: the harness's own folder, like harness/hear/ (git-ignored, never the film folder). */
export const wordsCacheDir = (): string => process.env.HARNESS_WORDS_CACHE || path.join(claudeConfig().harnessDir, 'words');
const pythonOf = (): string => process.env.HARNESS_WORDS_PYTHON || path.join(wordsHome(), 'env', '.venv', 'bin', 'python');
const runnerOf = (): string => process.env.HARNESS_WORDS_RUNNER || path.join(/*turbopackIgnore: true*/ process.cwd(), 'scripts', 'words', 'words.py');
const timeLimitMs = (): number => Number(process.env.HARNESS_WORDS_TIMEOUT_MS || 180_000);

/** The studio's Whisper runner (HARNESS_WHISPER_RUNNER for a test). */
const whisperRunnerOf = (): string => process.env.HARNESS_WHISPER_RUNNER || path.join(/*turbopackIgnore: true*/ studioDir(), 'tools', 'stt', 'whisper_words.py');

/** The sources in the order they are asked: THE one place the order is set. */
export function wordSources(): WordSource[] {
  return ['beside', 'local'];
}

export type LocalEngine = 'mlx' | 'whisper';
/** Which local model runs here: the MLX one on a Mac with Apple Silicon where it is installed, else the studio's
 *  Whisper when uv and its runner are there, else none. HARNESS_WORDS_ENGINE=mlx|whisper picks one by hand. */
export function localEngine(env: Record<string, string | undefined> = process.env, platform: string = process.platform, arch: string = process.arch): LocalEngine | undefined {
  if (env.HARNESS_WORDS_ENGINE === 'mlx') return mlxInstalled() ? 'mlx' : undefined;
  if (env.HARNESS_WORDS_ENGINE === 'whisper') return whisperReady() ? 'whisper' : undefined;
  if (platform === 'darwin' && arch === 'arm64' && mlxInstalled()) return 'mlx';
  return whisperReady() ? 'whisper' : undefined;
}

/** The names the studio's transcribe.py gives a clip's word files: stt.json and transcript.txt for the 480p draft in
 *  its own take<N>/ folder (<id>-take<N>-480p.mp4 or take<N>-480p.mp4), <clip name>-stt.json and
 *  <clip name>-transcript.txt for any other clip. */
export function wordFileNames(takeFile: string): { stt: string; transcript: string } {
  const folder = path.basename(path.dirname(takeFile));
  const stem = path.basename(takeFile).replace(/\.[^.]+$/, '');
  const m = /^take(\d+)$/.exec(folder);
  if (m && new RegExp(`^(?:.+-)?take${m[1]}-480p$`).test(stem)) return { stt: 'stt.json', transcript: 'transcript.txt' };
  return { stt: `${stem}-stt.json`, transcript: `${stem}-transcript.txt` };
}

/** Where a take's cached local words live: <cache>/<film>/<the take's folder in the film>/ when the file is in a film
 *  (…/assets/films/<film>/…), else <cache>/_files/<hash of its path>/. */
export function cacheFolder(takeFile: string, cache = wordsCacheDir()): string {
  const abs = path.resolve(takeFile);
  const m = /\/assets\/films\/([^/]+)\/(.+)$/.exec(abs);
  if (m && !m[2].split('/').includes('..')) return path.join(cache, m[1], path.dirname(m[2]));
  return path.join(cache, '_files', createHash('sha1').update(abs).digest('hex').slice(0, 16));
}

// ------------------------------------------------------------------------------------------------ reading

/** The entries of an stt.json (a list, or {words: [...]}) that are words or sounds with times; undefined if unreadable. */
export function parseStt(text: string): SttWord[] | undefined {
  let j: unknown;
  try { j = JSON.parse(text); } catch { return undefined; }
  const list = Array.isArray(j) ? j : (j && typeof j === 'object' && Array.isArray((j as { words?: unknown }).words) ? (j as { words: unknown[] }).words : undefined);
  if (!list) return undefined;
  const out: SttWord[] = [];
  for (const x of list as Record<string, unknown>[]) {
    if (!x || typeof x !== 'object' || x.type === 'spacing') continue;
    const start = Number(x.start), end = Number(x.end ?? x.start);
    const text = String(x.text ?? '').trim();
    if (!Number.isFinite(start) || !Number.isFinite(end) || end < start || !text) continue;
    out.push({ text, start, end, type: typeof x.type === 'string' ? x.type : 'word', ...(typeof x.logprob === 'number' ? { logprob: x.logprob } : {}) });
  }
  return out.sort((a, b) => a.start - b.start);
}

/** The words only (no "[door slams]", no audio events), in the cut check's shape. */
export const asCheckWords = (tw: TakeWords | undefined): { text: string; start: number; end: number }[] | undefined =>
  tw?.words.filter((w) => w.type === 'word' && !/^[[(].*[\])]$/.test(w.text)).map((w) => ({ text: w.text, start: w.start, end: w.end }));
/** The words only, in the placing engine's shape (placeEngineV2 Word: w, s, e; to the hundredth, as the survey stores). */
export const asEngineWords = (tw: TakeWords | undefined): { w: string; s: number; e: number }[] | undefined =>
  asCheckWords(tw)?.map((w) => ({ w: w.text, s: Math.round(w.start * 100) / 100, e: Math.round(w.end * 100) / 100 }));

const sigOf = async (f: string): Promise<string | undefined> => { const st = await fs.stat(f).catch(() => undefined); return st?.isFile() ? `${st.size}:${Math.floor(st.mtimeMs)}` : undefined; };

/** The stt.json beside the take (the studio's transcribe.py's), when there is one. */
const read = new Map<string, { sig: string; words: SttWord[] | undefined }>();
/** An stt.json's words, read again only when the file changes (a stat per ask, as the cut check wants). */
async function readStt(f: string): Promise<SttWord[] | undefined> {
  const sig = await sigOf(f);
  if (!sig) return undefined;
  const hit = read.get(f);
  if (hit?.sig === sig) return hit.words;
  const words = parseStt(await fs.readFile(f, 'utf8').catch(() => ''));
  read.set(f, { sig, words });
  return words;
}

async function besideWords(takeFile: string, file?: string): Promise<TakeWords | undefined> {
  const f = file ?? path.join(path.dirname(takeFile), wordFileNames(takeFile).stt);
  const words = await readStt(f);
  if (!words) return undefined;
  // a file this tool wrote beside the take (--beside) says so in its by-note
  const note = await fs.readFile(f.replace(/\.json$/, '.by.json'), 'utf8').then((t) => JSON.parse(t) as { by?: string }).catch(() => undefined);
  return { words, source: 'beside', by: note?.by ?? 'Whisper (the studio\'s transcribe.py)', file: f };
}

/** The cached local words, when they were made from the take file as it is now (same size and time). */
async function cachedWords(takeFile: string): Promise<TakeWords | undefined> {
  const dir = cacheFolder(takeFile);
  const n = wordFileNames(takeFile);
  const f = path.join(dir, n.stt);
  const note = await fs.readFile(f.replace(/\.json$/, '.by.json'), 'utf8').then((t) => JSON.parse(t) as { by?: string; sig?: string }).catch(() => undefined);
  if (!note?.sig || note.sig !== (await sigOf(takeFile))) return undefined;
  const words = await readStt(f);
  return words ? { words, source: 'local', by: note.by ?? 'local', file: f } : undefined;
}

// ------------------------------------------------------------------------------------------------ writing

/** transcript.txt as the studio's transcribe.py writes it: the words in phrases, a new phrase after a pause over
 *  0.5 s, each "[start-end] words" with times to the hundredth. */
export function phrasesOf(words: SttWord[], gap = 0.5): string {
  const out: SttWord[][] = [];
  let cur: SttWord[] = [];
  for (const w of words) {
    if (cur.length && w.start - cur[cur.length - 1].end > gap) { out.push(cur); cur = []; }
    cur.push(w);
  }
  if (cur.length) out.push(cur);
  return out.map((p) => `[${p[0].start.toFixed(2)}-${p[p.length - 1].end.toFixed(2)}] ${p.map((w) => w.text).join(' ')}`).join('\n') + '\n';
}

async function writeAtomic(f: string, text: string): Promise<void> {
  await fs.mkdir(path.dirname(f), { recursive: true });
  const tmp = `${f}.${process.pid}.part`;
  await fs.writeFile(tmp, text);
  await fs.rename(tmp, f);
}

/** Write stt.json (the words, the stt.json shape), its by-note (<name>.by.json: who made it, from what file, when) and
 *  transcript.txt into `dir`, under the names transcribe.py would give that take. */
export async function writeWordFiles(dir: string, takeFile: string, made: { words: SttWord[]; by: string; seconds?: number }): Promise<{ stt: string; transcript: string }> {
  const n = wordFileNames(takeFile);
  const stt = path.join(dir, n.stt), transcript = path.join(dir, n.transcript);
  await writeAtomic(stt, `${JSON.stringify(made.words, null, 1)}\n`);
  await writeAtomic(stt.replace(/\.json$/, '.by.json'), `${JSON.stringify({ by: made.by, take: path.resolve(takeFile), sig: await sigOf(takeFile), seconds: made.seconds, made: new Date().toISOString() }, null, 1)}\n`);
  await writeAtomic(transcript, phrasesOf(made.words.filter((w) => w.type === 'word')));
  return { stt, transcript };
}

// ------------------------------------------------------------------------------------------------ the local model

/** Whether the MLX model is installed: its Python and the mark scripts/words-setup.sh leaves after its self-test. */
export const mlxInstalled = (): boolean => existsSync(pythonOf()) && existsSync(path.join(wordsHome(), 'ready.json'));
/** Whether the studio's Whisper can run: uv on the PATH and the runner in the studio. */
const whisperReady = (): boolean => onPath('uv') !== 'uv' && existsSync(whisperRunnerOf());
/** Whether any local model can run here. */
export const localInstalled = (): boolean => localEngine() !== undefined;

type Q = { tail: Promise<unknown>; running: number; inflight: Map<string, Promise<TakeWords | undefined>>; said: Set<string>; ran: number; maxRunning: number };
const g = globalThis as unknown as { __localWords?: Q };
const Qs = (): Q => (g.__localWords ??= { tail: Promise.resolve(), running: 0, inflight: new Map(), said: new Set(), ran: 0, maxRunning: 0 });
/** For the tests: how many local runs were made, and the most at one time. */
export const localQueueStats = (): { ran: number; maxRunning: number; waiting: number } => ({ ran: Qs().ran, maxRunning: Qs().maxRunning, waiting: Qs().inflight.size });

const sayOnce = (key: string, msg: string): void => { const q = Qs(); if (q.said.has(key)) return; q.said.add(key); console.warn(`[local words] ${msg}`); };

/** The command and environment of a local model on one file, writing its words to `out`:
 *    mlx      `nice -n 10 <env python> scripts/words/words.py <file> --out <out>`, offline (the setup fetched the models);
 *    whisper  `nice -n 10 uv run … python <studio>/tools/stt/whisper_words.py <file> <out>` (its first run downloads the
 *             small.en model into the Hugging Face cache, as transcribe.py's does). */
export function localCommand(engine: LocalEngine, takeFile: string, out: string): { args: string[]; env: NodeJS.ProcessEnv } {
  if (engine === 'mlx') {
    const home = wordsHome();
    return { args: ['nice', '-n', '10', pythonOf(), runnerOf(), takeFile, '--out', out], env: childEnv({ WORDS_HOME: home, HF_HOME: path.join(home, 'hf'), HF_HUB_OFFLINE: '1', HF_HUB_DISABLE_TELEMETRY: '1', PYTHONDONTWRITEBYTECODE: '1', FFMPEG: process.env.WORDS_FFMPEG || FFMPEG }) };
  }
  return { args: ['nice', '-n', '10', onPath('uv'), 'run', '--quiet', '--no-project', '--python', '3.12', '--with', 'faster-whisper==1.2.1', 'python', whisperRunnerOf(), takeFile, out], env: childEnv({ HF_HUB_DISABLE_TELEMETRY: '1', PYTHONDONTWRITEBYTECODE: '1', HARNESS_FFMPEG: process.env.WORDS_FFMPEG || FFMPEG }) };
}

/** Run the local model on one file (localCommand), killed when over the time limit. */
function runLocal(takeFile: string, engine: LocalEngine): Promise<{ words: SttWord[]; by: string; seconds?: number } | undefined> {
  return new Promise((resolve) => {
    const out = path.join(os.tmpdir(), `hh-words-${process.pid}-${Date.now()}-${Math.random().toString(36).slice(2)}.json`);
    const cmd = localCommand(engine, takeFile, out);
    let err = '';
    const child = spawn(cmd.args[0], cmd.args.slice(1), { env: cmd.env, stdio: ['ignore', 'ignore', 'pipe'] });
    const timer = setTimeout(() => { if (child.pid && child.exitCode === null) { sayOnce(`time:${takeFile}`, `over ${timeLimitMs() / 1000} s on ${takeFile}: stopped`); child.kill('SIGKILL'); } }, timeLimitMs());
    child.stderr.on('data', (b: Buffer) => { if (err.length < 4000) err += b.toString(); });
    child.on('error', (e) => { clearTimeout(timer); sayOnce('spawn', `could not start the local model: ${e.message}`); resolve(undefined); });
    child.on('close', async (code) => {
      clearTimeout(timer);
      const text = await fs.readFile(out, 'utf8').catch(() => undefined);
      await fs.rm(out, { force: true });
      if (code !== 0 || text === undefined) {
        if (code === 2) sayOnce('incomplete', `the local model (${engine}) is not installed or incomplete: ${err.trim().split('\n').pop() ?? ''}`);
        else if (code !== null) sayOnce(`fail:${takeFile}`, `failed on ${takeFile} (exit ${code}): ${err.trim().split('\n').pop() ?? ''}`);
        resolve(undefined); return;
      }
      try {
        // words.py writes {by, words, seconds}; whisper_words.py the list of words alone
        const j = JSON.parse(text) as { by?: string; words?: unknown; seconds?: number } | unknown[];
        const list = Array.isArray(j) ? j : j.words ?? [];
        const words = parseStt(JSON.stringify(list)) ?? [];
        resolve({ words, by: Array.isArray(j) ? 'Whisper small.en (local)' : j.by ?? 'local', ...(!Array.isArray(j) && j.seconds !== undefined ? { seconds: j.seconds } : {}) });
      } catch { resolve(undefined); }
    });
  });
}

/** The local words of a take: cached, else made now (in the queue of one) and cached. Undefined when no local model can
 *  run here or it fails (said once in the log). */
export function localWords(takeFile: string, fresh = false): Promise<TakeWords | undefined> {
  const q = Qs();
  const key = path.resolve(takeFile);
  const had = q.inflight.get(key);
  if (had) return had;
  const job = (async () => {
    const hit = fresh ? undefined : await cachedWords(key);
    if (hit) return hit;
    const engine = localEngine();
    if (!engine) { sayOnce('missing', 'no local word model can run here: uv is not on the PATH or the studio\'s tools/stt/whisper_words.py is missing (on a Mac with Apple Silicon, scripts/words-setup.sh installs the faster one)'); return undefined; }
    // one at a time: wait for the job before this one
    const before = q.tail;
    let done!: () => void;
    q.tail = new Promise<void>((r) => { done = r; });
    await before.catch(() => undefined);
    try {
      const again = fresh ? undefined : await cachedWords(key);
      if (again) return again;
      q.running++; q.ran++; q.maxRunning = Math.max(q.maxRunning, q.running);
      const made = await runLocal(key, engine).finally(() => { q.running--; });
      if (!made) return undefined;
      const files = await writeWordFiles(cacheFolder(key), key, made);
      return { words: made.words, source: 'local' as const, by: made.by, file: files.stt };
    } finally { done(); }
  })().finally(() => q.inflight.delete(key));
  q.inflight.set(key, job);
  return job;
}

// ------------------------------------------------------------------------------------------------ the one reader

/** A take's word times, from the first source in wordSources() that has them: the stt.json beside the take, the local
 *  model (cached; made on demand unless `run: false`; with `wait: false` queued and not
 *  waited for). Undefined when none has them. */
export async function wordsFor(takeFile: string, o: WordsOptions = {}): Promise<TakeWords | undefined> {
  for (const s of wordSources()) {
    if (s === 'beside') { const w = await besideWords(takeFile); if (w) return w; }
    if (s === 'local') {
      const hit = await cachedWords(takeFile);
      if (hit) return hit;
      if (o.run === false) return undefined;
      const job = localWords(takeFile);
      if (o.wait === false) { job.catch(() => undefined); return undefined; }
      return job;
    }
  }
  return undefined;
}

/** The take file of a take folder: its one 480p draft, else its one mp4 (as transcribe.py picks). */
export async function takeFileIn(folder: string): Promise<string | undefined> {
  const names = (await fs.readdir(folder).catch(() => [] as string[])).filter((n) => /\.mp4$/i.test(n) && !n.startsWith('.')).sort();
  const drafts = names.filter((n) => n.endsWith('-480p.mp4'));
  const pick = drafts.length === 1 ? drafts[0] : names.length === 1 ? names[0] : undefined;
  return pick ? path.join(folder, pick) : undefined;
}

/** For the cut check (cut-check-files.ts loadWords): the words of a take folder relative to the film folder, in its
 *  shape; never waits for the model (queues it, so the next check has them). */
export async function checkWordsOf(filmDir: string, dir: string): Promise<{ text: string; start: number; end: number }[] | undefined> {
  if (!dir || dir.split('/').includes('..') || path.isAbsolute(dir)) return undefined;
  const folder = path.join(filmDir, dir);
  const file = await takeFileIn(folder);
  if (!file) return asCheckWords(await besideWords(folder, path.join(folder, 'stt.json')));
  return asCheckWords(await wordsFor(file, { wait: false }));
}
