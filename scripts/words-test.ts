// npm run words:test
// Local word times (src/server/edit/localWords.ts, scripts/words.ts): the file names transcribe.py uses, the cache
// folder, the order of the sources (the stt.json beside the take first, then the local model), which local model runs
// on which computer (MLX on a Mac with Apple Silicon where it is installed, else the studio's Whisper through uv),
// the stt.json shape and the by-note, the phrase file's format, the cache (kept while the take is the same file, made
// again when it changes), the queue of one, the time limit (the model's process killed), and the clean failure when the
// model is not installed or fails. Both models are stubs (a small node script standing in for scripts/words/words.py,
// and a fake `uv` running it as the studio's whisper_words.py would run), so no model is needed; everything is written
// under a temporary folder, never in a film.
import { promises as fs, existsSync, mkdtempSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';

let n = 0, bad = 0;
const ok = (name: string, cond: boolean, got?: unknown): void => { n++; if (!cond) { bad++; console.error(`✗ ${name}${got === undefined ? '' : `: ${JSON.stringify(got)}`}`); } else console.log(`✓ ${name}`); };

const T = mkdtempSync(path.join(os.tmpdir(), 'hh-words-test-'));
const HOME = path.join(T, 'home'), CACHE = path.join(T, 'cache'), FILM = path.join(T, 'assets', 'films', 'test-film');
const STUB = path.join(T, 'stub.cjs'), LOG = path.join(T, 'stub-log');
process.env.HARNESS_WORDS_HOME = HOME;
process.env.HARNESS_WORDS_CACHE = CACHE;
process.env.HARNESS_DIR = path.join(T, 'harness');
process.env.HARNESS_WORDS_PYTHON = process.execPath;
process.env.HARNESS_WORDS_RUNNER = STUB;
process.env.HARNESS_WORDS_ENGINE = 'mlx';
const BIN = path.join(T, 'bin'), WHISPER = path.join(T, 'whisper_words.py');

// the stub: writes the words the real runner would, after STUB_SLEEP ms; exits STUB_EXIT; notes overlapping runs and its pid
const stub = `
const fs = require('fs'), path = require('path');
const a = process.argv.slice(2);
const [media, out] = process.env.STUB_WHISPER ? a.slice(-2) : [a[0], a[2]];
const log = ${JSON.stringify(LOG)};
fs.mkdirSync(log, { recursive: true });
const busy = path.join(log, 'busy');
if (fs.existsSync(busy)) fs.writeFileSync(path.join(log, 'overlap-' + process.pid), media);
fs.writeFileSync(busy, String(process.pid));
fs.appendFileSync(path.join(log, 'runs'), media + '\\n');
fs.writeFileSync(path.join(log, 'pid'), String(process.pid));
const code = Number(process.env.STUB_EXIT || 0);
setTimeout(() => {
  fs.rmSync(busy, { force: true });
  if (code) { process.stderr.write('stub failure ' + code + '\\n'); process.exit(code); }
  const words = [
    { text: 'Okay,', start: 1.38, end: 1.68, type: 'word', logprob: -0.01 },
    { text: 'then', start: 2.1, end: 2.24, type: 'word', logprob: 0 },
    { text: 'light', start: 2.3, end: 2.52, type: 'word', logprob: 0 },
    { text: 'it.', start: 2.58, end: 2.74, type: 'word', logprob: 0 },
    { text: 'Bring', start: 3.32, end: 3.42, type: 'word', logprob: 0 },
    { text: 'oil.', start: 3.9, end: 4.4, type: 'word', logprob: 0 },
  ];
  // the Whisper runner writes the list alone (its words carry a probability, not a logprob)
  fs.writeFileSync(out, JSON.stringify(process.env.STUB_WHISPER ? words.map(({ logprob, ...w }) => ({ ...w, probability: 0.9 })) : { by: 'stub model', words, seconds: 5.0, took: 0.1 }));
}, Number(process.env.STUB_SLEEP || 50));
`;

async function take(rel: string, extra?: Record<string, string>): Promise<string> {
  const f = path.join(FILM, rel);
  await fs.mkdir(path.dirname(f), { recursive: true });
  await fs.writeFile(f, 'not really a video');
  for (const [k, v] of Object.entries(extra ?? {})) await fs.writeFile(path.join(path.dirname(f), k), v);
  return f;
}
const runs = async (): Promise<number> => (await fs.readFile(path.join(LOG, 'runs'), 'utf8').catch(() => '')).split('\n').filter(Boolean).length;
const alive = (pid: number): boolean => { try { process.kill(pid, 0); return true; } catch { return false; } };

(async () => {
  await fs.writeFile(STUB, stub);
  await fs.mkdir(HOME, { recursive: true });
  const L = await import('../src/server/edit/localWords');
  const { checkLines } = await import('./words');
  const warns: string[] = [];
  const warn = console.warn;
  console.warn = (...a: unknown[]) => { warns.push(a.join(' ')); };

  // ---- names, folders, order
  ok('the 480p draft in take<N>/ gets stt.json and transcript.txt', JSON.stringify(L.wordFileNames('/x/takes/take2/S4-take2-480p.mp4')) === JSON.stringify({ stt: 'stt.json', transcript: 'transcript.txt' }));
  ok('the older take<N>-480p.mp4 too', L.wordFileNames('/x/takes/take3/take3-480p.mp4').stt === 'stt.json');
  ok('any other clip gets <clip>-stt.json', L.wordFileNames('/x/takes/take2/S4-take2-1080p.mp4').stt === 'S4-take2-1080p-stt.json' && L.wordFileNames('/x/other/a.mp4').transcript === 'a-transcript.txt');
  ok('a film take is cached under <cache>/<film>/<its folder>', L.cacheFolder('/studio/assets/films/the-lighthouse/generations/S2/takes/take1/S2-take1-480p.mp4', '/c') === '/c/the-lighthouse/generations/S2/takes/take1');
  ok('a file outside a film under <cache>/_files/<hash>', /^\/c\/_files\/[0-9a-f]{16}$/.test(L.cacheFolder('/tmp/a.mp4', '/c')));
  ok('sources: beside, then local, nothing else (no paid service)', JSON.stringify(L.wordSources()) === '["beside","local"]');
  // which model: Whisper needs uv on the PATH and the studio's runner; MLX its installed env (none yet)
  await fs.mkdir(BIN, { recursive: true });
  await fs.writeFile(path.join(BIN, 'uv'), `#!/bin/sh\nSTUB_WHISPER=1 exec ${JSON.stringify(process.execPath)} ${JSON.stringify(STUB)} "$@"\n`, { mode: 0o755 });
  await fs.writeFile(WHISPER, '# stands in for the studio\'s tools/stt/whisper_words.py');
  process.env.HARNESS_WHISPER_RUNNER = WHISPER;
  const PATH0 = process.env.PATH;
  process.env.PATH = '/usr/bin:/bin';
  ok('no uv and no MLX: no local model', L.localEngine({}, 'linux', 'x64') === undefined && L.localEngine({}, 'darwin', 'arm64') === undefined);
  process.env.PATH = `${BIN}:/usr/bin:/bin`;
  ok('another computer: the studio\'s Whisper', L.localEngine({}, 'linux', 'x64') === 'whisper' && L.localEngine({}, 'darwin', 'x64') === 'whisper');
  ok('a Mac with Apple Silicon without the MLX setup: Whisper too', L.localEngine({}, 'darwin', 'arm64') === 'whisper');
  const wc = L.localCommand('whisper', '/f/t.mp4', '/o.json').args;
  ok('Whisper runs through uv as transcribe.py runs it', wc.slice(3).join(' ') === `${path.join(BIN, 'uv')} run --quiet --no-project --python 3.12 --with faster-whisper==1.2.1 python ${WHISPER} /f/t.mp4 /o.json`, wc);
  const tw = await take('generations/S9/takes/take1/S9-take1-480p.mp4');
  process.env.HARNESS_WORDS_ENGINE = 'whisper';
  const w0 = await L.wordsFor(tw);
  ok('Whisper\'s list of words read and cached, named as Whisper\'s', w0?.source === 'local' && w0.by === 'Whisper small.en (local)' && w0.words.length === 6, w0);
  process.env.HARNESS_WORDS_ENGINE = 'mlx';
  process.env.PATH = PATH0;
  await fs.rm(path.join(LOG, 'runs'), { force: true });

  // ---- parsing and the phrase file
  const parsed = L.parseStt(JSON.stringify({ words: [{ text: 'b', start: 2, end: 2.5, type: 'word' }, { text: ' ', start: 2.5, end: 2.6, type: 'spacing' }, { text: 'a', start: 1, end: 1.2, type: 'word' }, { text: '(laughs)', start: 3, end: 3.2, type: 'audio_event' }] }));
  ok('stt.json as {words: [...]}: spacing dropped, sorted', parsed?.map((w) => w.text).join() === 'a,b,(laughs)', parsed);
  ok('the cut check and the engine get words only', JSON.stringify(L.asEngineWords({ words: parsed!, source: 'beside', by: '', file: '' })) === '[{"w":"a","s":1,"e":1.2},{"w":"b","s":2,"e":2.5}]');
  ok('broken stt.json reads as none', L.parseStt('{') === undefined);
  const ph = L.phrasesOf([{ text: 'Okay,', start: 1.38, end: 1.68, type: 'word' }, { text: 'then', start: 2.1, end: 2.24, type: 'word' }, { text: 'There', start: 2.8, end: 3, type: 'word' }]);
  ok('transcript.txt: a phrase per pause over 0.5 s, "[start-end] words"', ph === '[1.38-2.24] Okay, then\n[2.80-3.00] There\n', ph);

  // ---- not installed
  const t1 = await take('generations/S1/takes/take1/S1-take1-480p.mp4');
  ok('not installed: no words', (await L.wordsFor(t1)) === undefined);
  await L.wordsFor(t1);
  ok('not installed: said once in the log', warns.filter((w) => /no local word model can run here/.test(w)).length === 1, warns);
  ok('not installed: the model was not started', (await runs()) === 0);
  await fs.writeFile(path.join(HOME, 'ready.json'), '{}');
  ok('installed once ready.json is there', L.localInstalled() && L.mlxInstalled());
  ok('a Mac with Apple Silicon and the MLX setup: MLX', L.localEngine({}, 'darwin', 'arm64') === 'mlx');

  // ---- the stt.json beside the take comes first
  const withEvents = [{ text: 'Hello', start: 0.5, end: 0.9, type: 'word', logprob: 0 }, { text: '(laughs)', start: 1, end: 1.5, type: 'audio_event' }];
  const t2 = await take('generations/S1/takes/take2/S1-take2-480p.mp4', { 'stt.json': JSON.stringify(withEvents) });
  const b = await L.wordsFor(t2);
  ok('a take with stt.json: its words, the model not run', b?.source === 'beside' && b.by === 'Whisper (the studio\'s transcribe.py)' && b.words.length === 2 && (await runs()) === 0, b);

  // ---- the local model, cached
  const a = await L.wordsFor(t1);
  ok('a take without: the local model\'s words', a?.source === 'local' && a.by === 'stub model' && a.words.length === 6, a);
  const dir = L.cacheFolder(t1);
  ok('cached under the harness\'s cache, not beside the take', a?.file === path.join(dir, 'stt.json') && !existsSync(path.join(path.dirname(t1), 'stt.json')));
  const saved = JSON.parse(await fs.readFile(path.join(dir, 'stt.json'), 'utf8')) as Record<string, unknown>[];
  ok('stt.json is a list of {text, start, end, type, logprob}', Array.isArray(saved) && saved.every((w) => Object.keys(w).join() === 'text,start,end,type,logprob' && w.type === 'word'), saved[0]);
  const note = JSON.parse(await fs.readFile(path.join(dir, 'stt.by.json'), 'utf8')) as { by: string; take: string; sig: string };
  ok('the by-note names the model and the take', note.by === 'stub model' && note.take === path.resolve(t1) && /^\d+:\d+$/.test(note.sig), note);
  const tx = await fs.readFile(path.join(dir, 'transcript.txt'), 'utf8');
  ok('transcript.txt in the film tool\'s phrase format', tx === '[1.38-2.74] Okay, then light it.\n[3.32-4.40] Bring oil.\n', tx);
  const again = await L.wordsFor(t1);
  ok('asked again: from the cache, the model not run again', again?.words.length === 6 && (await runs()) === 1);
  ok('read only (run: false) gives the cache too', (await L.wordsFor(t1, { run: false }))?.source === 'local');
  // the take replaced by a new file: the cache is stale
  await new Promise((r) => setTimeout(r, 20));
  await fs.writeFile(t1, 'a new take, longer than before');
  ok('a changed take: read only gives none', (await L.wordsFor(t1, { run: false })) === undefined);
  await L.wordsFor(t1);
  ok('a changed take: the model runs again', (await runs()) === 2);

  // ---- the queue of one
  process.env.STUB_SLEEP = '250';
  const many = await Promise.all([3, 4, 5].map((k) => take(`generations/S2/takes/take${k}/S2-take${k}-480p.mp4`)));
  const t0 = Date.now();
  const got = await Promise.all([...many, many[0]].map((f) => L.wordsFor(f)));
  const overlaps = (await fs.readdir(LOG)).filter((f) => f.startsWith('overlap-'));
  ok('three takes at once: all get words', got.every((x) => x?.words.length === 6));
  ok('one job at a time (never two models at once)', L.localQueueStats().maxRunning === 1 && overlaps.length === 0, { stats: L.localQueueStats(), overlaps });
  ok('the same take asked twice at once runs once', (await runs()) === 5, await runs());
  ok('one after the other (3 × 250 ms)', Date.now() - t0 >= 700, Date.now() - t0);
  // without waiting: none now, queued, there later
  const t6 = await take('generations/S2/takes/take6/S2-take6-480p.mp4');
  const now = await L.wordsFor(t6, { wait: false });
  ok('wait: false gives none at once', now === undefined);
  await new Promise((r) => setTimeout(r, 900));
  ok('… and the queued run filled the cache', (await L.wordsFor(t6, { run: false }))?.source === 'local');
  ok('the cut check\'s reader gives a take folder\'s words', (await L.checkWordsOf(FILM, 'generations/S2/takes/take6'))?.length === 6);
  ok('the cut check\'s reader prefers stt.json beside', (await L.checkWordsOf(FILM, 'generations/S1/takes/take2'))?.map((w) => w.text).join() === 'Hello');
  ok('the cut check\'s reader refuses ..', (await L.checkWordsOf(FILM, '../x')) === undefined);

  // ---- failures
  process.env.STUB_EXIT = '2'; process.env.STUB_SLEEP = '10';
  const t7 = await take('generations/S3/takes/take1/S3-take1-480p.mp4');
  ok('the model says it is incomplete (exit 2): no words', (await L.wordsFor(t7)) === undefined);
  ok('… said in the log', warns.some((w) => /not installed or incomplete/.test(w)), warns);
  process.env.STUB_EXIT = '1';
  const t8 = await take('generations/S3/takes/take2/S3-take2-480p.mp4');
  ok('the model fails (exit 1): no words, nothing cached', (await L.wordsFor(t8)) === undefined && !existsSync(path.join(L.cacheFolder(t8), 'stt.json')));
  ok('… said once, with the reason', warns.filter((w) => /failed on .*S3-take2.*stub failure 1/.test(w)).length === 1, warns);
  delete process.env.STUB_EXIT;
  process.env.STUB_SLEEP = '8000'; process.env.HARNESS_WORDS_TIMEOUT_MS = '300';
  const t9 = await take('generations/S3/takes/take3/S3-take3-480p.mp4');
  const s0 = Date.now();
  const late = await L.wordsFor(t9);
  const pid = Number(await fs.readFile(path.join(LOG, 'pid'), 'utf8'));
  ok('over the time limit: none, in time', late === undefined && Date.now() - s0 < 3000, Date.now() - s0);
  await new Promise((r) => setTimeout(r, 100));
  ok('… and the model\'s process was stopped', !alive(pid), pid);
  delete process.env.HARNESS_WORDS_TIMEOUT_MS; process.env.STUB_SLEEP = '10';
  const after = await take('generations/S3/takes/take4/S3-take4-480p.mp4');
  ok('the queue goes on after a failure', (await L.wordsFor(after))?.words.length === 6);

  // ---- the tool's line check
  const lc = checkLines(['Okay, then light it!', 'There is plenty of oil.'], (await L.wordsFor(t1))!.words);
  ok('lines: found in order with times; a reworded line NOT FOUND', lc[0].at?.[0] === 1.38 && lc[0].at?.[1] === 2.74 && !lc[1].at, lc);

  console.warn = warn;
  await fs.rm(T, { recursive: true, force: true });
  console.log(`\n${n - bad}/${n} passed`);
  process.exit(bad ? 1 : 0);
})();
