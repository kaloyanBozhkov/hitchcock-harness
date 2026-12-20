// npx tsx scripts/caption-words.ts --film <film> [--line <clip id>]… [--min 0.5] [--json]
// npx tsx scripts/caption-words.ts --film <film> --write [--reveal words] [--fade on] [--line <clip id>]…
//
// Subtitles word by word as spoken (the library is src/server/edit/captionWords.ts): for each
// subtitle line of the cut it finds the dialogue under it (the dialogue in use on the dialogue tracks there), reads
// those takes' word times (stt.json beside each take), puts them on the cut's clock (in, out, speed, a line over
// several clips), matches them to the line's own words (punctuation, case and small differences of transcription
// forgiven; a word the speech-to-text did not give takes a time between its neighbours) and prints the `words` it
// would set, with how sure it is per line, and the lines it could not time and why. Those lines keep no words and
// show whole. Arithmetic only: no model, no network.
//
// A dry run by default: it reads cut/working.json and the takes' stt.json and writes nothing.
// --write sends ONE drop into cut/alma/ (as Alma's changes go) that sets `words` on the lines it timed at or above
// --min (default 0.5), and with --reveal words (or line) sets the captions track's `reveal`, with --fade on (or off) its
// `fade` (lines, or word by word each word, fade in); nothing else changes.
// It prints the harness's answer.
//   --line sub12     only this line (more than one --line for more)
//   --repo <dir>     the studio folder (default: the harness's, HARNESS_FILM_REPO, else <app>/studio)
//   --wait 20        seconds to wait for the drop's answer
import fsAll from 'node:fs';
import path from 'node:path';
import type { TimelineTrack } from '../src/server/types';

const fs = fsAll.promises;
const args = process.argv.slice(2);
const flag = (k: string) => args.includes(`--${k}`);
const opt = (k: string): string | undefined => { const i = args.indexOf(`--${k}`); return i >= 0 ? args[i + 1] : undefined; };
const opts = (k: string): string[] => args.flatMap((a, i) => (a === `--${k}` && args[i + 1] ? [args[i + 1]] : []));
const writes = flag('write');

function stop(why: string, code = 0): never {
  console.log(why);
  process.exit(code);
}

// read only unless the drop is sent: a write under a film's folder throws
if (!writes) {
  const guarded = (p: unknown) => { const s = String(p instanceof URL ? p.pathname : p); return s.includes('assets/films'); };
  const fsm = fsAll as unknown as Record<string, unknown> & { promises: Record<string, unknown> };
  for (const k of ['writeFile', 'appendFile', 'rename', 'mkdir', 'rm', 'rmdir', 'unlink', 'copyFile', 'truncate', 'utimes', 'link', 'open'] as const) {
    for (const [obj, key] of [[fsm.promises, k], [fsm, `${k}Sync`]] as const) {
      const orig = obj[key] as ((...a: unknown[]) => unknown) | undefined;
      if (typeof orig !== 'function') continue;
      obj[key] = (...a: unknown[]) => {
        const writing = k !== 'open' || /[wa+]/.test(String(a[1] ?? 'r'));
        if (writing && (guarded(a[0]) || ((k === 'rename' || k === 'copyFile' || k === 'link') && guarded(a[1])))) throw new Error(`caption-words is read only here: ${k} ${String(a[0])} refused`);
        return orig.apply(obj, a);
      };
    }
  }
}

const stamp = () => new Date().toISOString().replace(/[-:]/g, '').replace('T', '-').slice(0, 15);
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

interface CutFile { fps: number; width?: number; height?: number; tracks: TimelineTrack[]; markers?: unknown[]; rev?: number }

async function main() {
  const slug = opt('film');
  // a film is a folder name under assets/films/ (letters, digits and dashes): nothing above or beside it
  if (slug !== undefined && !/^[a-z0-9][a-z0-9-]{0,80}$/.test(slug)) stop(`--film ${JSON.stringify(slug)} is not a film's folder name (letters, digits and dashes).`);
  if (!slug) stop('Say --film <film> (a dry run; --write to send the drop).');
  const reveal = opt('reveal');
  if (reveal !== undefined && reveal !== 'words' && reveal !== 'line') stop('--reveal is "words" (word by word) or "line" (whole lines).');
  const fade = opt('fade');
  if (fade !== undefined && fade !== 'on' && fade !== 'off') stop('--fade is "on" (lines, or words, fade in) or "off" (they appear hard).');
  const min = opt('min') !== undefined ? Number(opt('min')) : 0.5;
  if (!Number.isFinite(min) || min < 0 || min > 1) stop('--min is a number from 0 to 1.');
  const { harnessConfig } = await import('../src/server/config');
  const F = await import('../src/server/edit/cut-check-files');
  const W = await import('../src/server/edit/captionWords');
  const { smpte } = await import('../src/server/edit/cut-check');
  const repo = path.resolve(opt('repo') ?? harnessConfig().filmRepo);
  const dir = path.join(repo, 'assets', 'films', slug);
  if (!(await fs.stat(dir).catch(() => undefined))?.isDirectory()) stop(`There is no film folder ${dir} (is the drive connected?).`);
  const cutFile = path.join(dir, 'cut', 'working.json');
  let cut: CutFile;
  try { cut = JSON.parse(await fs.readFile(cutFile, 'utf8')) as CutFile; } catch { stop(`${cutFile} cannot be read.`); }
  if (!Array.isArray(cut.tracks) || typeof cut.fps !== 'number') stop(`${cutFile} does not read as a cut (fps and tracks).`);
  const only = opts('line');
  const wordsOf = await F.wordsFor(dir, cut);
  const timed = W.timeLines(cut, wordsOf, only.length ? new Set(only) : undefined);
  if (only.length) for (const id of only) if (!timed.some((l) => l.id === id)) console.log(`No subtitle line ${id} in the cut.`);
  if (!timed.length) stop('No subtitle lines (text clips on a captions track) to time.');
  const fps = cut.fps;
  const { tracks, set } = W.withWords(cut.tracks, timed, min, reveal as 'line' | 'words' | undefined, fade === undefined ? undefined : fade === 'on');

  if (flag('json')) {
    console.log(JSON.stringify({ cut: 'cut/working.json', rev: cut.rev, min, lines: timed }, null, 1));
    if (!writes) return;
  } else {
    const one = (s: string) => s.replace(/\n/g, ' / ');
    console.log(`Word times for the subtitles of ${slug}, the working cut${typeof cut.rev === 'number' ? ` (rev ${cut.rev})` : ''}, ${fps} fps.\n`);
    for (const l of timed) {
      const head = `${l.id} ${smpte(l.at, fps)} “${one(l.text)}”`;
      if (!l.words) { console.log(`${head}\n  not timed: ${l.why}`); continue; }
      const low = l.confidence < min ? ` (below ${min}: left whole)` : '';
      console.log(`${head}\n  ${l.confidence.toFixed(2)}, ${l.found} of ${l.total} words found${l.missed.length ? `, not heard: ${l.missed.map((w) => `“${w}”`).join(' ')} (between their neighbours)` : ''}${low}`);
      console.log(`  ${l.words.map((w) => `${w.text}@${Math.round(w.t * fps)}f`).join(' ')}`);
    }
    const not = timed.filter((l) => !l.words);
    const lows = timed.filter((l) => l.words).sort((a, b) => a.confidence - b.confidence).slice(0, 5);
    console.log(`\n${set.length} of ${timed.length} lines timed${set.length < timed.filter((l) => l.words).length ? ` (${timed.filter((l) => l.words).length - set.length} more below ${min}, left whole)` : ''}; ${not.length} not timed${not.length ? ':' : '.'}`);
    for (const l of not) console.log(`  ${l.id} ${smpte(l.at, fps)} “${one(l.text)}”: ${l.why}`);
    if (lows.length) console.log(`Least sure: ${lows.map((l) => `${l.id} ${l.confidence.toFixed(2)}`).join(', ')}.`);
  }

  const capTracks = [...new Set(timed.map((l) => l.track))];
  const note = `subtitle word times: ${set.length} of ${timed.length} lines on ${capTracks.join(', ')} timed from the takes' word times${reveal ? `; ${capTracks.join(', ')} ${reveal === 'words' ? 'word by word' : 'whole lines'}` : ''}${fade ? `; ${capTracks.join(', ')} ${fade === 'on' ? 'fade in' : 'no fade'}` : ''}`;
  if (!writes) stop(`\nDry run: nothing written. With --write it sends one drop: "${note}".`);
  if (typeof cut.rev !== 'number') stop('cut/working.json has no rev: open the film\'s Edit page once.');
  if (!set.length && !reveal && !fade) stop('Nothing to write: no line timed.');
  const drop = { basedOnRev: cut.rev, note, tracks, markers: cut.markers ?? [] };
  const dropDir = path.join(dir, 'cut', 'alma');
  await fs.mkdir(dropDir, { recursive: true });
  const base = stamp();
  let nm = `${base}.json`;
  for (let k = 2; await fs.stat(path.join(dropDir, nm)).then(() => true, () => false); k++) nm = `${base}-${k}.json`;
  const file = path.join(dropDir, nm);
  await fs.writeFile(`${file}.tmp`, `${JSON.stringify(drop, null, 1)}\n`);
  await fs.rename(`${file}.tmp`, file);
  console.log(`Drop sent: cut/alma/${nm}`);
  const ans = file.replace(/\.json$/, '.answer.json');
  const until = Date.now() + Math.max(1, Number(opt('wait') ?? 20)) * 1000;
  while (Date.now() < until) {
    const a = await fs.readFile(ans, 'utf8').then((x) => JSON.parse(x) as unknown).catch(() => undefined);
    if (a) stop(`Answer: ${JSON.stringify(a)}`);
    await sleep(500);
  }
  stop(`No answer yet in cut/alma/${path.basename(ans)}: read it in a moment.`);
}

main().catch((e) => { console.log(`caption-words could not run: ${(e as Error).message}`); process.exit(1); });
