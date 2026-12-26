// The live film for the placing engine, read from its folder, read only: every scene's planned
// shots in play order with the lines of its scene file, every take with its pieces (the cuts the app uses, harness/
// shots.json or a hand cuts.json), its transcript's words with their times (stt.json), the SHOT sections of the prompt it
// was sent with, and the take's hand records (its under.json; a pick-up's stands record or shots file). The parsing is
// placeScript.ts's. Nothing here writes; the pieces' picture features are measured by ffmpeg on this Mac
// (measureTake: six frames a second at 32 × 32, three frames a piece) and kept in this
// server's memory.
import { asEngineWords, wordsFor } from './localWords';
import { execFile } from 'node:child_process';
import { promises as fs } from 'node:fs';
import path from 'node:path';
import type { FilmTarget } from '../actions/film';
import { readStands, placeTag, type StandsRecord } from '@/components/shots/stands';
import { parseShotId } from '@/components/edit/shotCols';
import { readPlan, promptShots } from '../films/read/shotlist';
import { characterNames } from '../films/read/script';
import { parseSent } from '../films/read/sent';
import { filmShots, sceneOfFolder } from './shots';
import { FFMPEG } from './probe';
import type { PieceFeature } from './placeFeatures';
import { genOfSrc, piecesOf, playOrder, promptSections, quotes, sceneShots, type LiveFilm, type LiveGen, type LiveTake, type MomentScene } from './placeScript';
import type { HandPlaces } from './placing';
import type { Word } from './placeEngineV2';
import { childEnv } from '../childEnv';

const readJson = (f: string): Promise<unknown> => fs.readFile(f, 'utf8').then((x) => JSON.parse(x) as unknown, () => undefined);
const readText = (f: string): Promise<string | undefined> => fs.readFile(f, 'utf8').catch(() => undefined);
const r2 = (x: number) => Math.round(x * 100) / 100;
const natCmp = (a: string, b: string) => a.localeCompare(b, undefined, { numeric: true });

/** A take's transcript words (stt.json): spoken words only, with their start and end. */
export async function sttWords(dir: string): Promise<{ words?: Word[]; at?: number }> {
  const f = path.join(dir, 'stt.json');
  const v = await readJson(f);
  const list = Array.isArray(v) ? v : Array.isArray((v as { words?: unknown })?.words) ? (v as { words: unknown[] }).words : undefined;
  if (!list) return {};
  const st = await fs.stat(f).catch(() => undefined);
  const words = (list as { text?: string; start?: number; end?: number; type?: string }[])
    .filter((x) => x && x.type !== 'audio_event' && x.type !== 'spacing' && typeof x.text === 'string' && typeof x.start === 'number' && !/^\[.*\]$/.test(x.text.trim()))
    .map((x) => ({ w: x.text!.trim(), s: r2(x.start!), e: r2(x.end ?? x.start!) }));
  return { words, ...(st ? { at: Math.floor(st.mtimeMs) } : {}) };
}

/** The prompt a take was sent with: its `*-sent.json` (record_sent.py), else a `stored-prompt.txt` beside it; and from
 *  the sent record (read as server/films/read/sent.ts reads it) its list of what it holds and whether it names a previz
 *  take. */
async function takeSent(dir: string): Promise<Pick<LiveTake, 'prompt' | 'holds' | 'fromPreviz'>> {
  const names = await fs.readdir(dir).catch(() => [] as string[]);
  const sentName = names.find((n) => /-sent\.json$/i.test(n) && !n.startsWith('.'));
  const raw = sentName ? await readJson(path.join(dir, sentName)) : undefined;
  const rec = raw ? parseSent(raw, `generations/${sentName}`) : undefined;
  const text = rec?.prompt.text ?? (names.includes('stored-prompt.txt') ? await readText(path.join(dir, 'stored-prompt.txt')) : undefined);
  return {
    ...(text ? { prompt: { head: text.slice(0, 1500), shots: promptSections(text), lines: quotes(text) } } : {}),
    ...(rec?.holds ? { holds: rec.holds } : {}),
    ...(rec?.layout?.previzTake ? { fromPreviz: true } : {}),
  };
}

async function readGens(film: FilmTarget): Promise<LiveGen[]> {
  const out: LiveGen[] = [];
  for (const root of ['generations', 'blocks']) {
    const names = (await fs.readdir(path.join(film.dir, root), { withFileTypes: true }).catch(() => [])).filter((e) => (e.isDirectory() || e.isSymbolicLink()) && /^(S\d+(?:\.\d+)?[A-Z]?|FIX-.+)$/.test(e.name)).map((e) => e.name);
    for (const name of names) {
      const dir = path.join(film.dir, root, name);
      const scene = sceneOfFolder([root, name]);
      if (!scene) continue;
      const plan = readPlan(await readJson(path.join(dir, `${name}-shots.json`)));
      const prompts = (await fs.readdir(path.join(dir, 'prompt')).catch(() => [] as string[])).filter((n) => new RegExp(`^${name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}-prompt-v\\d+\\.txt$`).test(n)).sort(natCmp);
      const newest = prompts.length ? await readText(path.join(dir, 'prompt', prompts[prompts.length - 1])) : undefined;
      out.push({ name, scene, ...(plan ? { plan } : {}), ...(newest ? { prompt: promptShots(newest), newest: { shots: promptSections(newest), lines: quotes(newest) } } : {}) });
    }
  }
  return out;
}

/** The scenes of the cut in the order they first play (cut/working.json's picture track). */
async function cutOrder(film: FilmTarget): Promise<string[]> {
  const cut = (await readJson(path.join(film.dir, 'cut', 'working.json'))) as { tracks?: { id: string; kind?: string; clips: { at: number; scene?: string; takeRef?: { scene: string } }[] }[] } | undefined;
  const v = cut?.tracks?.find((t) => t.id === 'V1') ?? cut?.tracks?.find((t) => t.kind === 'video');
  const out: string[] = [];
  for (const c of [...(v?.clips ?? [])].sort((a, b) => a.at - b.at)) { const s = c.scene ?? c.takeRef?.scene; if (s && !out.includes(s)) out.push(s); }
  return out;
}

/** A take's hand record, the kind and what it says of each piece (null: no planned shot); `places` undefined when the
 *  record does not list the take's pieces one to one (it still wins; nothing is compared). */
export interface Hand { kind: 'under' | 'stands' | 'shots file'; places?: HandPlaces }
export interface LiveTakeX extends LiveTake { abs: string; hand?: Hand; group?: string; variation?: boolean }

/** The film as the engine reads it (see the head). Read only; no take is cut (`filmShots` with no queue). */
export type LiveFilmX = Omit<LiveFilm, 'takes'> & { takes: LiveTakeX[] };
export async function readLiveFilm(film: FilmTarget): Promise<LiveFilmX> {
  const [{ takes: shots }, gens, script, order0] = await Promise.all([
    filmShots(film, () => undefined, { queue: false }), readGens(film), readText(path.join(film.dir, 'script.md')), cutOrder(film),
  ]);
  const takes: LiveTakeX[] = [];
  const standsOf = new Map<string, StandsRecord | undefined>();
  for (const t of shots) {
    if (t.state !== 'ready' || !t.seconds || !t.cuts) continue;
    const gen = genOfSrc(t.src);
    const pickup = !t.group && !t.variation && gen !== t.scene && /^FIX-/i.test(gen);
    const rel = t.src.replace(/^assets\/films\/[^/]+\//, '');
    const abs = path.join(film.dir, rel);
    const dir = path.dirname(abs);
    const st = await fs.stat(abs).catch(() => undefined);
    if (!st) continue;
    const [beside, sent] = await Promise.all([sttWords(dir), takeSent(dir)]);
    let { words, at } = beside;
    // no transcript beside the take: the words the Mac hears by itself (localWords.ts, cached in the app's
    // own folder; about a second a take the first time, nothing when the local model is not installed). A transcript
    // that arrives later is newer, so the take is filed again with it.
    if (!words) {
      const lw = await wordsFor(abs, { wait: true }).catch(() => undefined);
      const w = asEngineWords(lw);
      if (lw && w?.length) { words = w; at = Math.floor((await fs.stat(lw.file).catch(() => undefined))?.mtimeMs ?? 0) || undefined; }
    }
    const n = t.cuts.length + 1;
    let hand: Hand | undefined;
    // a scene's own take's under.json (not one that names its own shots in order: that says nothing)
    if (t.under && !t.under.every((x, k) => x === String(k + 1))) hand = { kind: 'under', ...(t.under.length === n ? { places: t.under.map((x) => (x ? [`${t.scene}:${x}`] : null)) } : {}) };
    if (pickup) {
      const gdir = path.join(dir, '..', '..');
      if (!standsOf.has(gen)) standsOf.set(gen, readStands(await readJson(path.join(gdir, `${gen}-stands.json`))));
      const rec = standsOf.get(gen);
      if (rec) {
        const list = rec.takes?.[path.basename(dir)] ?? rec.shots;
        hand = { kind: 'stands', ...(list.length === n ? { places: list.map((s) => s.places.map((p) => `${s.scene ?? rec.scene ?? t.scene}:${placeTag(p)}`)) } : {}) };
      } else {
        const plan = readPlan(await readJson(path.join(gdir, `${gen}-shots.json`)));
        if (plan?.length === n && plan.every((p) => parseShotId(p.id))) hand = { kind: 'shots file', places: plan.map((p) => [`${t.scene}:${placeTag(p.id)}`]) };
      }
    }
    takes.push({
      src: t.src, rel, abs, scene: t.scene, name: t.name, gen, pickup, seconds: t.seconds, cuts: t.cuts, made: t.made ?? Math.floor(st.mtimeMs), size: st.size, mtime: Math.floor(st.mtimeMs),
      ...sent, ...(words ? { words } : {}), ...(at ? { sttAt: at } : {}), ...(hand ? { hand } : {}),
      ...(t.group ? { group: t.group } : {}), ...(t.variation ? { variation: true } : {}),
    });
  }
  const ids = [...new Set([...gens.filter((g) => g.name === g.scene).map((g) => g.scene), ...takes.map((t) => t.scene)])].sort(natCmp);
  const moments: MomentScene[] = [], cast = script ? characterNames(script) : [];
  for (const id of ids) {
    const text = await readText(path.join(film.dir, 'generations', id, `${id}-scene.md`));
    const sh = text ? sceneShots(text, cast) : [];
    const plan = gens.find((g) => g.name === id)?.plan;
    for (const s of sh) { const p = plan?.find((x) => x.id.toLowerCase() === s.id); if (p?.t0 !== undefined && p?.t1 !== undefined) s.seconds = Math.round((p.t1 - p.t0) * 100) / 100; }
    if (sh.length) moments.push({ id, title: '', shots: sh });
  }
  return { film: film.slug, scenes: ids, order: playOrder(script ?? '', ids, order0), gens, takes, moments };
}

/** The takes the engine files: a scene's own takes and pick-ups (not a test's, not a variation). */
export const placeable = (t: LiveTakeX): boolean => !t.group && !t.variation && (t.gen === t.scene || t.pickup);

// ---- the pieces' picture features (measured, kept in memory)

const FPS = 6, W = 32;
const g = globalThis as unknown as { __placeFeats?: Map<string, PieceFeature[]> };
const feats = (g.__placeFeats ??= new Map());

function frames(abs: string): Promise<Uint8Array | undefined> {
  return new Promise((resolve) => {
    execFile(FFMPEG, ['-v', 'error', '-i', abs, '-vf', `fps=${FPS},scale=${W}:${W}:flags=area`, '-an', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
      { env: childEnv(), signal: AbortSignal.timeout(90000), maxBuffer: 256 << 20, encoding: 'buffer' }, (err, out) => resolve(err || !out.length ? undefined : new Uint8Array(out.buffer, out.byteOffset, out.length)));
  });
}
/** One 32 × 32 frame's 8 × 8 thumbnail and colour histogram (tests/take-place/measure.ts frameFeature). */
export function frameFeature(px: Uint8Array, off: number): PieceFeature['frames'][number] {
  const thumb = new Array<number>(8 * 8 * 3).fill(0);
  const hist = new Array<number>(64).fill(0);
  for (let y = 0; y < W; y++) for (let x = 0; x < W; x++) {
    const i = off + (y * W + x) * 3;
    const r = px[i], gg = px[i + 1], b = px[i + 2];
    const c = ((y >> 2) * 8 + (x >> 2)) * 3;
    thumb[c] += r; thumb[c + 1] += gg; thumb[c + 2] += b;
    hist[((r >> 6) << 4) | ((gg >> 6) << 2) | (b >> 6)]++;
  }
  return { thumb: thumb.map((v) => Math.round(v / 16)), hist: hist.map((v) => Math.min(255, Math.round((v / (W * W)) * 255))) };
}
/** The features of a take's pieces (three frames each, a fifth, a half and four fifths through, a little away from its
 *  ends); undefined when ffmpeg cannot read the file. */
export async function measureTake(t: Pick<LiveTake, 'cuts' | 'seconds' | 'mtime'> & { abs: string }): Promise<PieceFeature[] | undefined> {
  const key = `${t.abs}|${t.mtime}|${t.cuts.join(',')}`;
  if (feats.has(key)) return feats.get(key);
  const px = await frames(t.abs);
  if (!px) return undefined;
  const count = Math.floor(px.length / (W * W * 3));
  const out = piecesOf(t).map(({ from, to }) => {
    const pad = Math.min(0.2, (to - from) / 5);
    const at = [0.2, 0.5, 0.8].map((q) => from + pad + q * Math.max(0, to - from - 2 * pad));
    return { frames: at.map((s) => Math.max(0, Math.min(count - 1, Math.round(s * FPS)))).map((i) => frameFeature(px, i * W * W * 3)) };
  });
  feats.set(key, out);
  return out;
}
