// npm run join-words -- --film <film> [--scene S1 | S2.1] [--json] [--state <cut .json or .json.gz>] [--repo <dir>]
//
// Words at the joins (the check is src/components/edit/joinWords.ts, the reading
// src/server/edit/joinWordsFilm.ts): per scene of the film's working cut (or the cut file given), every word that will
// be heard, clip by clip, and each join of its dialogue clips with its result (right, chopped, twice, missing,
// overlap) and the fixes that would set it right, as data: nothing is applied. Read only: a write under the studio's
// films throws. No model is run, nothing is sent anywhere. Exit 0 always (a check, not a gate).
import fsAll from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import type { CutLike } from '../src/server/edit/cut-check';
import type { HeardWord, Join, SceneJoins } from '../src/components/edit/joinWords';

const fs = fsAll.promises;
const args = process.argv.slice(2);
const flag = (k: string) => args.includes(`--${k}`);
const opt = (k: string): string | undefined => { const i = args.indexOf(`--${k}`); return i >= 0 ? args[i + 1] : undefined; };

// read only: a write under the studio's films throws
{
  const guarded = (p: unknown) => { const s = String(p instanceof URL ? p.pathname : p); return s.includes('assets/films') || s.includes(`${path.sep}studio${path.sep}`); };
  const fsm = fsAll as unknown as Record<string, unknown> & { promises: Record<string, unknown> };
  for (const k of ['writeFile', 'appendFile', 'rename', 'mkdir', 'rm', 'rmdir', 'unlink', 'copyFile', 'truncate', 'utimes', 'link'] as const) {
    for (const [obj, key] of [[fsm.promises, k], [fsm, `${k}Sync`]] as const) {
      const orig = obj[key] as ((...a: unknown[]) => unknown) | undefined;
      if (typeof orig !== 'function') continue;
      obj[key] = (...a: unknown[]) => { if (guarded(a[0]) || ((k === 'rename' || k === 'copyFile' || k === 'link') && guarded(a[1]))) throw new Error(`join-words is read only: ${k} ${String(a[0])} refused`); return orig.apply(obj, a); };
    }
  }
}

function stop(why: string): never { console.log(why); process.exit(0); }

async function readCut(f: string): Promise<(CutLike & { rev?: number }) | undefined> {
  try {
    const buf = await fs.readFile(f);
    const j = JSON.parse(f.endsWith('.gz') ? zlib.gunzipSync(buf).toString('utf8') : buf.toString('utf8')) as CutLike & { rev?: number };
    return Array.isArray(j.tracks) && typeof j.fps === 'number' ? j : undefined;
  } catch { return undefined; }
}

const sec = (x: number) => x.toFixed(3);

async function main() {
  const slug = opt('film');
  // a film is a folder name under assets/films/ (letters, digits and dashes): nothing above or beside it
  if (slug !== undefined && !/^[a-z0-9][a-z0-9-]{0,80}$/.test(slug)) stop(`--film ${JSON.stringify(slug)} is not a film's folder name (letters, digits and dashes).`);
  if (!slug) stop('Say --film <film> (and --scene S1 for one scene).');
  const { harnessConfig } = await import('../src/server/config');
  const C = await import('../src/server/edit/cut-check');
  const R = await import('../src/server/edit/joinWordsFilm');
  const repo = path.resolve(opt('repo') ?? harnessConfig().filmRepo);
  const dir = path.join(repo, 'assets', 'films', slug);
  if (!(await fs.stat(dir).catch(() => undefined))?.isDirectory()) stop(`There is no film folder ${dir} (is the drive connected?).`);
  const stateArg = opt('state');
  const cutFile = stateArg ? path.resolve(stateArg) : path.join(dir, 'cut', 'working.json');
  const cut = await readCut(cutFile);
  if (!cut) stop(`${cutFile} does not read as a cut (fps and tracks).`);
  // the film's shown scene names: --scene takes a name or a folder id; the lines say "S2.1 (folder S7)"
  const { sceneNamesOfFilm } = await import('../src/server/films/read/sceneNames');
  const { sceneTextBoth } = await import('../src/lib/scene-id');
  const names = await sceneNamesOfFilm(slug, dir);
  const said = opt('scene');
  const scene = said ? Object.entries(names).find(([, n]) => n === said)?.[0] ?? said : undefined;
  const r = await R.readFilmJoins(dir, { cut, ...(scene ? { scene } : {}) });
  if (flag('json')) { console.log(JSON.stringify(r, null, 1)); return; }
  if (Object.keys(names).length) { const log = console.log; console.log = (...a: unknown[]) => log(...a.map((x) => (typeof x === 'string' ? sceneTextBoth(names, x) : x))); }
  const fps = cut.fps;
  const tc = (t: number) => C.smpte(t, fps);

  console.log(`Words at the joins of ${slug}, ${stateArg ? path.basename(cutFile) : 'the working cut'}${typeof cut.rev === 'number' ? ` (rev ${cut.rev})` : ''}.`);
  if (scene && !r.scenes.length) console.log(`No dialogue clips of ${scene} in the cut.`);
  for (const s of r.scenes) printScene(s, r.linesFrom[s.scene], tc);
  const counts = new Map<string, Map<string, number>>();
  for (const s of r.scenes) {
    const m = new Map<string, number>();
    for (const j of s.joins) { const k = j.continuous ? 'right (runs on)' : j.result; m.set(k, (m.get(k) ?? 0) + 1); }
    counts.set(s.scene, m);
  }
  console.log('\nJoins per scene:');
  for (const [s, m] of counts) console.log(`  ${s}: ${[...m].map(([k, n]) => `${n} ${k}`).join(', ') || 'no joins'}`);
  console.log(`\nTime: reading ${r.ms.read.toFixed(0)} ms; the check ${r.ms.check.toFixed(1)} ms (${Object.entries(r.ms.perScene).map(([k, v]) => `${k} ${v.toFixed(1)}`).join(', ')}).`);
}

function printScene(s: SceneJoins, linesFrom: string | undefined, tc: (t: number) => string) {
  console.log(`\n== ${s.scene}, ${tc(s.from)} to ${tc(s.to)}${linesFrom ? `; script lines from ${linesFrom}` : '; no script lines'}`);
  console.log('Heard, clip by clip:');
  const byClip = new Map<string, HeardWord[]>();
  for (const h of s.heard) byClip.set(`${h.track} ${h.clip}`, [...(byClip.get(`${h.track} ${h.clip}`) ?? []), h]);
  const laneKeys = new Set(s.lane.map((l) => `${l.track} ${l.clip}`));
  for (const l of s.lane) {
    const k = `${l.track} ${l.clip}`;
    console.log(`  ${k} · ${l.take}${l.shot ? ` · shot ${l.shot}` : ''} · ${sec(l.in)}–${sec(l.out)} of the take at ${sec(l.at)}${l.muted ? ' · muted' : ''}`);
    printWords(byClip.get(k) ?? []);
  }
  for (const [k, hs] of byClip) {
    if (laneKeys.has(k)) continue;
    console.log(`  ${k} · ${hs[0].take} (laid over the lane)`);
    printWords(hs);
  }
  if (s.noWords.length) console.log(`  No word times: ${s.noWords.map((x) => `${x.track} ${x.clip} (${x.take})`).join(', ')}`);
  console.log('Joins:');
  if (!s.joins.length) console.log('  none (one clip)');
  s.joins.forEach((j, n) => printJoin(j, n + 1));
  if (s.unheard.length) console.log(`Lines of ${s.scene} not heard (less than half of their words): ${s.unheard.map((l) => `${l.id} ${l.who ?? ''} “${l.text}”`).join('; ')}`);
}

function printWords(hs: HeardWord[]) {
  if (!hs.length) { console.log('      (no words heard)'); return; }
  let line: string | undefined;
  let row: string[] = [];
  const flush = () => { if (row.length) console.log(`      ${line ? `[${line}] ` : '[no line] '}${row.join(' ')}`); row = []; };
  for (const h of hs) {
    if (h.line !== line) { flush(); line = h.line; }
    const also = h.also?.length ? `+${h.also.map((o) => o.track).join('+')}` : '';
    row.push(`${h.text}@${h.s.toFixed(2)}${h.chopped ? `(chopped ${h.chopped})` : ''}${also ? `(${also})` : ''}`);
  }
  flush();
}

function printJoin(j: Join, n: number) {
  const side = (x: Join['before']) => `${x.track} ${x.clip} ${x.take}${x.shot ? ` shot ${x.shot}` : ''}`;
  const head = `  ${n}. ${j.tc} ${side(j.before)} → ${side(j.after)}${j.to > j.at + 1e-6 ? ` (${(j.to - j.at).toFixed(3)} s apart)` : ''}`;
  if (j.continuous) { console.log(`${head}: right (the take runs on)`); return; }
  console.log(`${head}: ${j.result.toUpperCase()}${j.note ? ` (${j.note})` : ''}`);
  for (const p of j.problems) {
    console.log(`     ${p.kind}: ${p.words}`);
    for (const f of p.fixes) {
      console.log(`       - ${f.preferred ? '[first] ' : ''}${f.label}${f.safe ? '' : ` — NOT SAFE: ${f.why ?? ''}`}${f.loses?.length ? ` (also takes out: ${f.loses.join(' ')})` : ''}`);
      for (const c of f.changes) console.log(`           ${c.op === 'set' ? `set ${c.track} ${c.clip} ${JSON.stringify(c.set)}` : `add on ${c.track}${c.newTrack ? ` (new track "${c.newTrack.name}")` : ''}: ${JSON.stringify({ src: c.clip.src, in: c.clip.in, out: c.clip.out, at: c.clip.at })}`}`);
    }
  }
}

main().catch((e) => { console.log(`The check could not run: ${(e as Error).stack ?? (e as Error).message}`); process.exit(0); });
