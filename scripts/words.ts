// npm run words -- <take mp4 or take folder> [--out <dir>] [--beside] [--again] [--lines <file>] [--quiet]
// Local word times for a take, free and on this computer (src/server/edit/localWords.ts): on a Mac with Apple Silicon
// where scripts/words-setup.sh was run, Parakeet TDT 0.6B v2 hears it and wav2vec2 places each word
// (scripts/words/words.py); anywhere else the studio's Whisper (tools/stt/whisper_words.py, through uv). Writes stt.json
// (the shape the app and the studio's tools read: [{text, start, end, type: "word", logprob}]), its by-note stt.by.json
// (the models, the take, when) and transcript.txt (the phrases, as the studio's tools/stt/transcribe.py writes them),
// under the names that tool gives the clip.
//   default   into the harness's own cache, harness/words/<film>/<take folder>/ (src/server/edit/localWords.ts), which
//             the app reads; nothing is written beside the take
//   --out     also copied into <dir>
//   --beside  also written beside the take (into the film): refused when a stt.json is already there, unless --again
//   --again   run the model again even when the cache has the take
//   --lines   check the planned lines against the words heard (a JSON list of strings or {"text"}, {"lines": [...]},
//             or a generation's <G>-shots.json "lines"): each found, in order, or NOT FOUND
// Exit 0 when done; 1 when the model failed or a line was not found; 2 when no local model can run here.
import { promises as fs } from 'node:fs';
import path from 'node:path';
import { cacheFolder, localInstalled, localWords, phrasesOf, takeFileIn, wordFileNames, writeWordFiles, type SttWord } from '../src/server/edit/localWords';

const args = process.argv.slice(2);
const opt = (k: string): string | undefined => { const i = args.indexOf(`--${k}`); return i >= 0 ? args[i + 1] : undefined; };
const flag = (k: string): boolean => args.includes(`--${k}`);
const target = args.find((a, i) => !a.startsWith('--') && !['--out', '--lines'].includes(args[i - 1] ?? ''));

const norm = (t: string): string[] => t.replace(/[’‘]/g, "'").replace(/\[[^\]]*\]|\([^)]*\)/g, ' ').toLowerCase().replace(/[-—–]/g, ' ')
  .replace(/[^a-z0-9' ]+/g, ' ').split(/\s+/).map((w) => w.replace(/^'+|'+$/g, '')).filter(Boolean);

/** Each planned line found in the words, in order (exact tokens), else NOT FOUND. */
export function checkLines(lines: string[], words: SttWord[]): { line: string; at?: [number, number] }[] {
  const heard: { t: string; s: number; e: number }[] = [];
  for (const w of words.filter((x) => x.type === 'word')) for (const t of norm(w.text)) heard.push({ t, s: w.start, e: w.end });
  let cursor = 0;
  return lines.map((line) => {
    const toks = norm(line);
    if (!toks.length) return { line };
    for (let p = cursor; p + toks.length <= heard.length; p++) {
      if (toks.every((t, k) => heard[p + k].t === t)) { cursor = p + toks.length; return { line, at: [heard[p].s, heard[p + toks.length - 1].e] as [number, number] }; }
    }
    return { line };
  });
}

async function readLines(f: string): Promise<string[]> {
  const j = JSON.parse(await fs.readFile(f, 'utf8')) as unknown;
  const list = Array.isArray(j) ? j : ((j as { lines?: unknown[] })?.lines ?? []);
  return (list as unknown[]).map((x) => (typeof x === 'string' ? x : String((x as { text?: string; line?: string })?.text ?? (x as { line?: string })?.line ?? ''))).filter(Boolean);
}

async function main(): Promise<number> {
  if (!target) { console.log('usage: npm run words -- <take mp4 or take folder> [--out <dir>] [--beside] [--again] [--lines <file>]'); return 1; }
  const abs = path.resolve(target);
  const st = await fs.stat(abs).catch(() => undefined);
  if (!st) { console.log(`no such file or folder: ${abs}`); return 1; }
  const file = st.isDirectory() ? await takeFileIn(abs) : abs;
  if (!file) { console.log(`${abs}: no single 480p draft or mp4 in it; name the file`); return 1; }
  if (!localInstalled()) { console.log('no local word model can run here: install uv (setup.sh says how), or on a Mac with Apple Silicon run scripts/words-setup.sh'); return 2; }
  const names = wordFileNames(file);
  const beside = path.join(path.dirname(file), names.stt);
  if (flag('beside') && !flag('again') && (await fs.stat(beside).catch(() => undefined))) {
    console.log(`${beside} is already there (the studio's transcribe.py's, or an earlier run): not replaced; --again replaces it`); return 1;
  }
  const t0 = Date.now();
  const got = await localWords(file, flag('again'));
  if (!got) { console.log(`the local model gave nothing for ${file} (see the message above)`); return 1; }
  const secs = ((Date.now() - t0) / 1000).toFixed(1);
  const words = got.words;
  console.log(`${file}\n  ${words.filter((w) => w.type === 'word').length} words by ${got.by} (${secs} s${got.file.startsWith(cacheFolder(file)) && Date.now() - t0 < 300 ? ', from the cache' : ''})\n  ${got.file}`);
  const by = (await fs.readFile(got.file.replace(/\.json$/, '.by.json'), 'utf8').then((t) => JSON.parse(t) as { seconds?: number }).catch(() => ({}))) as { seconds?: number };
  for (const [flagOn, dir] of [[!!opt('out'), opt('out')], [flag('beside'), path.dirname(file)]] as const) {
    if (!flagOn || !dir) continue;
    const w = await writeWordFiles(path.resolve(dir), file, { words, by: got.by, seconds: by.seconds });
    console.log(`  wrote ${w.stt}, ${w.transcript}`);
  }
  if (!flag('quiet')) for (const l of phrasesOf(words.filter((w) => w.type === 'word')).trim().split('\n')) console.log(`  ${l}`);
  if (opt('lines')) {
    const rows = checkLines(await readLines(opt('lines')!), words);
    console.log('lines against the words, in order:');
    for (const [i, r] of rows.entries()) console.log(`  ${String(i + 1).padStart(2)}  ${r.at ? `found      ${r.at[0].toFixed(2)}-${r.at[1].toFixed(2)}` : 'NOT FOUND           '}  "${r.line}"`);
    if (rows.some((r) => !r.at)) return 1;
  }
  return 0;
}

if (process.argv[1] && /scripts\/words\.ts$/.test(process.argv[1])) main().then((c) => process.exit(c), (e) => { console.error(e); process.exit(1); });
