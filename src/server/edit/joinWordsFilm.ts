// Words at the joins, for a film (the check is components/edit/joinWords.ts). Reads, never writes:
//   - the cut (cut/working.json, or the cut given);
//   - the script's spoken lines per scene: generations/<S>/<S>-lines.json when the scene has one (the lines as the
//     takes were asked for), else script.md's `## Script` (plan.ts parseScript), the lines with a speaker;
//   - the word times of every take the cut plays and every take of its scenes: the stt.json beside the take, else
//     the local words already made and cached (localWords.ts, `run: false`: no model is run, nothing is queued);
//   - who is in frame in each planned shot (generations/<S>/<S>-shots.json `in_frame`) and where each take's pieces
//     are filed (harness/place.json), for the shot a picture clip without `shot` shows and the scenes a take may speak.
import { promises as fs } from 'node:fs';
import path from 'node:path';
import { performance } from 'node:perf_hooks';
import { filmRel, wordDirs, type CutLike, type Word } from './cut-check';
import { loadWords } from './cut-check-files';
import { asCheckWords, takeFileIn, wordsFor } from './localWords';
import { parseScript } from './plan';
import { readPlaceFile, type PlaceRecord } from './placeRecord';
import { checkSceneJoins, pieceWords, scenesOf, type JoinInput, type PieceWords, type SceneJoins, type ScriptLine, type TakeSource } from '@/components/edit/joinWords';
import type { TimelineClip } from '../types';
import { SCENE_ID } from '@/lib/scene-id';

const readJson = async <T>(f: string): Promise<T | undefined> => fs.readFile(f, 'utf8').then((t) => JSON.parse(t) as T, () => undefined);

export interface FilmJoins {
  slug: string;
  scenes: SceneJoins[];
  /** Where each scene's lines were read from. */
  linesFrom: Record<string, string>;
  /** Milliseconds: reading the files, and the check itself (all scenes, and each). */
  ms: { read: number; check: number; perScene: Record<string, number> };
}

/** The spoken lines of every scene, and where each scene's came from. */
export async function filmLines(filmDir: string): Promise<{ lines: ScriptLine[]; from: Record<string, string> }> {
  const md = await fs.readFile(path.join(filmDir, 'script.md'), 'utf8').catch(() => undefined);
  const sc = md ? parseScript(md) : undefined;
  const ids = sc?.scenes.map((s) => s.id) ?? [];
  // scenes with a lines file but not in the script still count
  for (const n of await fs.readdir(path.join(filmDir, 'generations')).catch(() => [] as string[])) if (SCENE_ID.test(n) && !ids.includes(n)) ids.push(n);
  const lines: ScriptLine[] = [];
  const from: Record<string, string> = {};
  for (const id of ids) {
    const f = path.join('generations', id, `${id}-lines.json`);
    const j = await readJson<unknown>(path.join(filmDir, f));
    let got: { who?: string; text: string }[] | undefined;
    if (Array.isArray(j)) {
      got = (j as { who?: unknown; text?: unknown }[]).filter((x) => x && typeof x.text === 'string' && x.text.trim()).map((x) => ({ ...(typeof x.who === 'string' ? { who: x.who } : {}), text: String(x.text) }));
      if (got.length) from[id] = f;
    }
    if (!got?.length) {
      const s = sc?.scenes.find((x) => x.id === id);
      got = (s?.items ?? []).filter((x) => x.who).map((x) => ({ who: x.who, text: x.text }));
      if (got.length) from[id] = 'script.md';
    }
    got.forEach((l, k) => lines.push({ scene: id, n: k + 1, ...l }));
  }
  return { lines, from };
}

/** The take folders of a scene: generations/<S>/takes/take<N>, generations/<S>-<x>/… and generations/FIX-<S>-<x>/…. */
async function sceneTakeDirs(filmDir: string, scene: string): Promise<string[]> {
  const out: string[] = [];
  const re = new RegExp(`^(?:FIX-)?${scene}(?:-.+)?$`);
  for (const g of (await fs.readdir(path.join(filmDir, 'generations')).catch(() => [] as string[])).filter((n) => re.test(n)).sort()) {
    for (const t of (await fs.readdir(path.join(filmDir, 'generations', g, 'takes')).catch(() => [] as string[])).filter((n) => /^take\d+$/.test(n)).sort((a, b) => Number(a.slice(4)) - Number(b.slice(4)))) {
      out.push(`generations/${g}/takes/${t}`);
    }
  }
  return out;
}

/** A take folder's words: the stt.json beside its file, else the cached local words; never runs the local model. */
async function dirWords(filmDir: string, dir: string): Promise<{ words?: Word[]; file?: string }> {
  if (!dir || dir.split('/').includes('..') || path.isAbsolute(dir)) return {};
  const folder = path.join(filmDir, dir);
  const file = await takeFileIn(folder);
  const w = file ? asCheckWords(await wordsFor(file, { run: false })) : undefined;
  if (w?.length) return { words: w, file };
  const m = await loadWords(filmDir, [dir]);
  return { words: m.get(dir), file };
}

/** Read everything the check needs for a film's cut. */
export async function joinInputFor(filmDir: string, cut: CutLike, scenes?: string[]): Promise<{ input: JoinInput; linesFrom: Record<string, string> }> {
  const slug = path.basename(filmDir);
  const { lines, from } = await filmLines(filmDir);
  // the take folders: those the cut plays, and every take of its scenes (a missing line may be laid from one)
  const words = new Map<string, Word[] | undefined>();
  const files = new Map<string, string | undefined>();
  const playDirs = wordDirs(cut);
  await Promise.all(playDirs.map(async (d) => { const r = await dirWords(filmDir, d); words.set(d, r.words); files.set(d, r.file); }));
  const wordsOf = (d: string) => words.get(d);
  const want = scenes ?? scenesOf(cut.tracks, cut.fps, wordsOf);
  const extra = (await Promise.all(want.map((s) => sceneTakeDirs(filmDir, s)))).flat().filter((d) => !words.has(d));
  await Promise.all(extra.map(async (d) => { const r = await dirWords(filmDir, d); words.set(d, r.words); files.set(d, r.file); }));
  const takes: TakeSource[] = [];
  for (const [d, w] of words) {
    const f = files.get(d);
    if (!w?.length || !f) continue;
    const m = /^generations\/([^/]+)\/takes\/take(\d+)$/.exec(d);
    const g = m?.[1], n = m?.[2];
    const scene = g ? (/^(?:FIX-)?(S\d+(?:\.\d+)?[A-Za-z]?)/.exec(g)?.[1] ?? g) : undefined;
    takes.push({
      dir: d, src: `assets/films/${slug}/${path.relative(filmDir, f)}`,
      label: g && n ? (g === scene ? `${scene} take ${n}` : `${g} take ${n}`) : d,
      ...(g && n && scene ? { takeRef: { scene, take: g === scene ? `take ${n}` : `${g} · take ${n}` } } : {}),
    });
  }
  // where each take's pieces are filed, and who is in each planned shot
  const place = await readPlaceFile({ dir: filmDir });
  const recByDir = new Map<string, PlaceRecord>();
  for (const r of Object.values(place.takes)) recByDir.set(path.dirname(r.take), r);
  const shotsOf = new Map<string, Map<string, string[]>>();
  const sceneIds = [...new Set([...lines.map((l) => l.scene), ...want])];
  await Promise.all(sceneIds.map(async (s) => {
    for (const f of ['generations', 'blocks']) {
      const j = await readJson<{ shots?: { id?: string | number; in_frame?: string[] }[] }>(path.join(filmDir, f, s, `${s}-shots.json`));
      if (j?.shots) { shotsOf.set(s, new Map(j.shots.map((x, i) => [String(x.id ?? i + 1), Array.isArray(x.in_frame) ? x.in_frame : []]))); return; }
    }
  }));
  const shotAt = (pic: TimelineClip, srcT: number): { scene: string; shot: string } | undefined => {
    const sc = pic.scene ?? pic.takeRef?.scene;
    if (pic.shot !== undefined && sc) return { scene: sc, shot: String(pic.shot) };
    const rel = filmRel(pic.madeFrom ?? pic.src);
    const r = place.takes[rel];
    const p = r?.pieces.find((x) => srcT >= x.from - 1e-6 && srcT < x.to - 1e-6);
    if (!p?.places.length) return undefined;
    let at = p.places[0];
    for (const m of [...(p.marks ?? [])].sort((a, b) => a.t - b.t)) if (m.t <= srcT + 1e-6) at = m.place;
    const [scene, shot] = at.split(':');
    return scene && shot ? { scene, shot } : undefined;
  };
  const input: JoinInput = {
    fps: cut.fps, tracks: cut.tracks, lines, wordsOf, takes,
    scenesOfTake: (d) => [...new Set((recByDir.get(d)?.pieces ?? []).flatMap((p) => p.places.map((x) => x.split(':')[0])))],
    shotAt,
    inFrame: (s, shot) => shotsOf.get(s)?.get(shot),
  };
  return { input, linesFrom: from };
}

/** The words at the joins of a film's cut (its working cut unless one is given), every scene or one. */
export async function readFilmJoins(filmDir: string, o: { scene?: string; cut?: CutLike } = {}): Promise<FilmJoins> {
  const t0 = performance.now();
  const cut = o.cut ?? await readJson<CutLike>(path.join(filmDir, 'cut', 'working.json'));
  if (!cut || !Array.isArray(cut.tracks) || typeof cut.fps !== 'number') throw new Error(`${path.join(filmDir, 'cut', 'working.json')} does not read as a cut`);
  const { input, linesFrom } = await joinInputFor(filmDir, cut, o.scene ? [o.scene] : undefined);
  const t1 = performance.now();
  const order = scenesOf(cut.tracks, cut.fps, input.wordsOf).filter((s) => !o.scene || s === o.scene);
  const perScene: Record<string, number> = {};
  const scenes = order.map((s) => { const a = performance.now(); const r = checkSceneJoins(input, s); perScene[s] = performance.now() - a; return r; });
  const t2 = performance.now();
  return { slug: path.basename(filmDir), scenes, linesFrom, ms: { read: t1 - t0, check: t2 - t1, perScene } };
}

/** The words each piece of a take holds and their script lines (the place record's pieces, the take's words). */
export async function takePieceWords(filmDir: string, takeFile: string): Promise<PieceWords[] | undefined> {
  const rel = filmRel(takeFile);
  const r = (await readPlaceFile({ dir: filmDir })).takes[rel];
  if (!r) return undefined;
  const { words } = await dirWords(filmDir, path.dirname(rel));
  if (!words) return undefined;
  const { lines } = await filmLines(filmDir);
  const scenes = new Set([r.scene, ...r.pieces.flatMap((p) => p.places.map((x) => x.split(':')[0]))]);
  return pieceWords(r.pieces, words, lines.filter((l) => scenes.has(l.scene)));
}
