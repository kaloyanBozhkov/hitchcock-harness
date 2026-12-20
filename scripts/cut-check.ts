// npx tsx scripts/cut-check.ts --film <film> [--state <cut .json or .json.gz>] [--json]
// npx tsx scripts/cut-check.ts --film <film> --fix-words [--dry]
// npx tsx scripts/cut-check.ts --film <film> --dip-music --depth <dB> [--dry]
//
// The cut check (the library is src/server/edit/cut-check.ts): arithmetic on the cut and its takes' word
// times (stt.json), no model, no network. It lists, with film time, clip and the fix in frames: a word chopped off at
// a sound clip's end or start, the same frames of a take played twice, black inside a scene where the shot runs on;
// then gaps to check by eye, and notes (a title card that is not about 2 s, the music not dipping under a line). A
// sound laid on purpose over the next or the last shot is never a fault. Reads the working cut (cut/working.json) by
// default, or the cut file given; writes nothing. Exit 0 always (a check, not a gate).
//
// --fix-words writes ONE drop into cut/alma/ that carries every chopped word (the clip's sound to the word's end plus
// 5 frames with a 5-frame fade, in place or on a free dialogue track beside), and prints the harness's answer.
// --dip-music --depth 8 writes ONE drop that lowers the music 8 dB under every spoken line and title card (0.25 s
// before to 0.25 s after, dips under 0.5 s apart joined, 0.25 s ramps). Depth has no default: the user picks it.
// --dry prints what either would write, and writes nothing. Neither runs by itself: Alma runs them.
//   --repo <dir>   the film repo (default: the harness's, HARNESS_FILM_REPO)
//   --wait 20      seconds to wait for the drop's answer
import fsAll from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import type { Timeline, TimelineTrack } from '../src/server/types';

const fs = fsAll.promises;
const args = process.argv.slice(2);
const flag = (k: string) => args.includes(`--${k}`);
const opt = (k: string): string | undefined => { const i = args.indexOf(`--${k}`); return i >= 0 ? args[i + 1] : undefined; };
const writes = (flag('fix-words') || flag('dip-music')) && !flag('dry');

function stop(why: string, code = 0): never {
  console.log(why);
  process.exit(code);
}

// read only unless a drop is sent: a write under the studio folder or a film folder throws
if (!writes) {
  const guarded = (p: unknown) => { const s = String(p instanceof URL ? p.pathname : p); return s.includes('assets/films'); };
  const fsm = fsAll as unknown as Record<string, unknown> & { promises: Record<string, unknown> };
  for (const k of ['writeFile', 'appendFile', 'rename', 'mkdir', 'rm', 'rmdir', 'unlink', 'copyFile', 'truncate', 'utimes', 'link'] as const) {
    for (const [obj, key] of [[fsm.promises, k], [fsm, `${k}Sync`]] as const) {
      const orig = obj[key] as ((...a: unknown[]) => unknown) | undefined;
      if (typeof orig !== 'function') continue;
      obj[key] = (...a: unknown[]) => { if (guarded(a[0]) || ((k === 'rename' || k === 'copyFile' || k === 'link') && guarded(a[1]))) throw new Error(`cut-check is read only here: ${k} ${String(a[0])} refused`); return orig.apply(obj, a); };
    }
  }
}

const stamp = () => new Date().toISOString().replace(/[-:]/g, '').replace('T', '-').slice(0, 15);
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

interface CutFile { fps: number; width?: number; height?: number; tracks: TimelineTrack[]; markers?: unknown[]; rev?: number }

async function readCut(f: string): Promise<CutFile | undefined> {
  try {
    const buf = await fs.readFile(f);
    const text = f.endsWith('.gz') ? zlib.gunzipSync(buf).toString('utf8') : buf.toString('utf8');
    const j = JSON.parse(text) as CutFile;
    return Array.isArray(j.tracks) && typeof j.fps === 'number' ? j : undefined;
  } catch { return undefined; }
}

async function main() {
  const slug = opt('film');
  // a film is a folder name under assets/films/ (letters, digits and dashes): nothing above or beside it
  if (slug !== undefined && !/^[a-z0-9][a-z0-9-]{0,80}$/.test(slug)) stop(`--film ${JSON.stringify(slug)} is not a film's folder name (letters, digits and dashes).`);
  if (!slug) stop('Say --film <film> (and --state <cut file> to check another cut than the working one).');
  const { harnessConfig } = await import('../src/server/config');
  const C = await import('../src/server/edit/cut-check');
  const F = await import('../src/server/edit/cut-check-files');
  const repo = path.resolve(opt('repo') ?? harnessConfig().filmRepo);
  const dir = path.join(repo, 'assets', 'films', slug);
  if (!(await fs.stat(dir).catch(() => undefined))?.isDirectory()) stop(`There is no film folder ${dir}.`);
  const stateArg = opt('state');
  const cutFile = stateArg ? path.resolve(stateArg) : path.join(dir, 'cut', 'working.json');
  const cut = await readCut(cutFile);
  if (!cut) stop(`${cutFile} does not read as a cut (fps and tracks).`);
  const { report, wordsOf } = await F.checkFilmCut(dir, cut);

  if (flag('fix-words') || flag('dip-music')) {
    if (stateArg && !flag('dry')) stop('A drop is made on the working cut only: leave out --state, or add --dry to look.');
    if (typeof cut.rev !== 'number' && !flag('dry')) stop('cut/working.json has no rev: open the film\'s Edit page once.');
    let tracks: TimelineTrack[];
    let note: string;
    if (flag('fix-words')) {
      const M = await import('../src/components/edit/model');
      const fileSeconds = await F.fileSecondsFor(dir);
      const asTl = (tr: TimelineTrack[]): Timeline => ({ version: 'w', at: '', fps: cut.fps as Timeline['fps'], width: cut.width ?? 1080, height: cut.height ?? 1920, tracks: tr, markers: [] });
      const res = C.fixWords(cut, report, wordsOf, {
        fileSeconds,
        partnerOf: (tr, trackId, clipId) => M.partnerOf(asTl(tr), { trackId, clipId }),
        sideTrack: (tr, t, from, to) => M.sideTrack(asTl(tr), t, from, to),
      });
      for (const s of res.skipped) console.log(`Not carried: ${s}`);
      if (!res.done.length) stop(report.faults.some((f) => f.kind === 'word-end' || f.kind === 'word-start') ? 'No chopped word could be carried (above).' : 'No chopped word in the cut: nothing to write.');
      tracks = res.tracks;
      const list = res.done.join('; ');
      note = `cut check: ${res.done.length === 1 ? 'a chopped word carried' : `${res.done.length} chopped words carried`}: ${list}`;
      if (note.length > 300) note = `cut check: ${res.done.length} chopped words carried (${res.done.slice(0, 2).join('; ')}; and ${res.done.length - 2} more)`.slice(0, 300);
      console.log(`Carries ${res.done.length}:`);
      for (const d of res.done) console.log(`  ${d}`);
      const left = C.checkCut({ fps: cut.fps, tracks }, wordsOf).faults.filter((f) => f.kind === 'word-end' || f.kind === 'word-start');
      console.log(left.length ? `After it the check still finds ${left.length} chopped word${left.length === 1 ? '' : 's'}:\n${left.map((f) => `  ${f.words}`).join('\n')}` : 'After it the check finds no chopped word.');
    } else {
      const depth = Number(opt('depth'));
      if (!opt('depth') || !Number.isFinite(depth) || depth <= 0 || depth > 40) stop('Say --depth <dB> (from 1 to 40): how far the music goes down under the lines. It has no default; the user picks it for the film.');
      const lines = C.spokenLines(cut, wordsOf);
      const res = C.dipMusic(cut, lines, depth);
      for (const p of res.problems) console.log(`Not done: ${p}`);
      if (!res.clips.length) stop(`Nothing to dip: ${report.music}.`);
      tracks = res.tracks;
      note = `music dipped ${depth} dB under ${lines.length} spoken lines and the title cards (${res.regions.length} dips, 0.25 s before to 0.25 s after, 0.25 s ramps) on ${res.clips.join(', ')}`;
      console.log(`Dips ${res.regions.length} (${lines.length} lines and the cards) on ${res.clips.join(', ')}:`);
      for (const r of res.regions) console.log(`  ${C.smpte(r.s, cut.fps)} to ${C.smpte(r.e, cut.fps)}`);
      if (res.hadPoints) console.log(`The music already had ${res.hadPoints} level points: the dips go on top of them.`);
    }
    const drop = { basedOnRev: cut.rev ?? 0, note, tracks, markers: cut.markers ?? [] };
    console.log(`Note: ${note}`);
    if (flag('dry')) stop('Dry run: nothing written. Leave out --dry to send it as one drop (cut/alma/).');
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

  if (flag('json')) {
    console.log(JSON.stringify({ cut: stateArg ? cutFile : 'cut/working.json', ...report }, null, 1));
    return;
  }
  const head = (s: string, n: number) => console.log(`\n${s} (${n})${n ? '' : ': none'}`);
  console.log(`Cut check of ${slug}, ${stateArg ? path.basename(cutFile) : 'the working cut'}${typeof cut.rev === 'number' ? ` (rev ${cut.rev})` : ''}.`);
  head('Faults', report.faults.length);
  for (const f of report.faults) console.log(`  ${f.words}`);
  head('Check these (black inside a scene: the cut cannot say if it was meant)', report.check.length);
  for (const f of report.check) console.log(`  ${f.words}`);
  head('Notes', report.notes.length);
  for (const f of report.notes) console.log(`  ${f.words}`);
  const s = report.sound;
  console.log(`\nWord times: ${s.withWords} of ${s.clips} playing sound clips have them${s.without.length ? `; take clips without: ${s.without.map((x) => `${x.track} ${x.clip}${x.label ? ` (${x.label})` : ''}`).join(', ')}` : ''}.`);
  console.log(`Music: ${report.music}.`);
}

main().catch((e) => { console.log(`The check could not run: ${(e as Error).message}`); process.exit(0); });
