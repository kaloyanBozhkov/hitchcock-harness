// The phone's cut stream: rather than playing the cut bit by bit, each new bit is rendered once, and it plays from one
// cut to the other. The phone plays the cut AS THE PAGE
// SHOWS IT (the working cut with its edits, or a version viewed) as one HLS stream, which Safari plays natively in a
// <video>: the picture in pieces (stream-plan.ts: one per clip of the lowest picture track, cut to 6 s at most), each
// encoded once at 480p and kept by what its frames are, so after an edit only the pieces that changed are encoded; the
// sound as one mix of the whole cut, made again only when the sound changed, as a separate audio rendition. Nothing is
// saved as a version and nothing is written into cut/renders/ or a version: everything goes into the film's
// cut/stream.nosync/ (never synced, skipped by the film watcher and the files lists, not one of the film's records):
//   p/<key>.m4s, p/<key>.json   a piece's media part (its clock from 0) and what it is (its init, frames, bytes)
//   i/<sha>.mp4                 an init part (codec and size), shared by every piece encoded the same way
//   a/<key>.mp4, a/<key>.m3u8   the sound of a cut: AAC 128k in fragmented MP4, one file, its playlist in byte ranges
//   plans/<sid>.json            a stream's plan (its pieces in order, its sound), so it is served after a restart
//   tmp/                        work in progress, renamed into place when whole
// The cache is held under a size (HARNESS_STREAM_CACHE_MB, default 1024 MB a film): past it, the files used longest
// ago go first, never one of the stream being made or played.
// Building is on demand (POST …/cut/stream) and in this server's memory, one stream per film at a time: a newer cut
// takes over and the older one stops at its next piece. Pieces are made two at a time, or one at a time while a cut
// render (the 480p or a master) runs, so the stream never starves it. The swap and stop scripts are not held up by it
// (a stream cut short loses nothing: its files are whole or not there); its ffmpeg are stopped on SIGTERM.
import { spawn } from 'node:child_process';
import { promises as fs } from 'node:fs';
import path from 'node:path';
import { createHash } from 'node:crypto';
import { hasPlanned } from '@/components/edit/planned';
import type { FilmTarget } from '../actions/film';
import type { Timeline } from '../types';
import { buildGraph } from './render';
import { adopt, jobScope, stopJob, type JobProcs } from './render-job';
import { FFMPEG } from './probe';
import { planStream, STREAM_FORMAT, type PiecePlan, type StreamPlan } from './stream-plan';
import { AAC_PRIMING, avcCodec, setEditStart, shiftDecodeTimes, splitFragmented } from './stream-mp4';
import { childEnv } from '../childEnv';

export const STREAM_DIR = 'cut/stream.nosync';
const CACHE_MB = (): number => Math.max(64, Number(process.env.HARNESS_STREAM_CACHE_MB) || 1024);
/** The share of a build's percent the sound takes when it is made too (measured: the sound of a 2–2.5 minute cut takes
 *  1.3–1.8 s, a 5 s piece 0.15–0.3 s). */
const SOUND_SHARE = 0.25;

export type StreamStage = 'ask' | 'building' | 'ready' | 'failed' | 'stopped';
/** Measured on an Apple Silicon Mac (two real films of 112 s and 144 s, pieces two at a time): a first build of every
 *  piece takes 0.034–0.038 s per second of film, the sound 1.3–1.8 s. A build guessed longer than ASK_OVER seconds waits
 *  for a press ("Prepare to play"); anything shorter starts by itself. */
export const PIECE_SECONDS_PER_FILM_SECOND = 0.04, SOUND_SECONDS = 2, ASK_OVER = 30;
export const guessSeconds = (missingFrames: number, fps: number, sound: boolean): number =>
  Math.round(((missingFrames / fps) * PIECE_SECONDS_PER_FILM_SECOND + (sound ? SOUND_SECONDS : 0)) * 10) / 10;
export interface StreamState {
  sid: string; state: StreamStage; percent: number;
  /** Pieces in the stream, and how many had to be made for it (0: all were there). */
  pieces: number; toMake: number; soundToMake: boolean;
  frames: number; fps: number;
  error?: string; seconds?: number;
  /** How long the build is guessed to take (guessSeconds); with state 'ask' it waits for `go`. */
  guess?: number;
  /** The master playlist, once ready. */
  url?: string;
}
interface Build extends StreamState { film: string; plan: StreamPlan; procs: JobProcs; startedAt: number }
interface Streams { builds: Map<string, Build>; latest: Map<string, string>; inflight: Map<string, Promise<void>>; onTerm?: boolean }
const g = globalThis as unknown as { __cutStreams?: Streams };
const S: Streams = (g.__cutStreams ??= { builds: new Map(), latest: new Map(), inflight: new Map() });

if (!S.onTerm && process.listenerCount('SIGTERM') > 0) {
  S.onTerm = true;
  process.on('SIGTERM', () => { for (const b of S.builds.values()) if (b.state === 'building') stopJob(b.procs, 1500); });
  process.on('exit', () => { for (const b of S.builds.values()) for (const p of b.procs.children) if (p.exitCode === null && p.signalCode === null) p.kill('SIGKILL'); });
}

/** The film's cache; HARNESS_STREAM_DIR=<folder> puts it in <folder>/<film> instead (the scripts' timings on a real
 *  film, which must never write into the film's folder). */
const dirOf = (film: FilmTarget) => (process.env.HARNESS_STREAM_DIR ? path.join(process.env.HARNESS_STREAM_DIR, film.slug) : path.join(film.dir, STREAM_DIR));
const sha = (b: Uint8Array | string) => createHash('sha1').update(b).digest('hex').slice(0, 20);
const exists = (f: string) => fs.access(f).then(() => true, () => false);
/** The cut render queue's state (render.ts keeps it on globalThis): a render running or waiting. */
const renderBusy = (): boolean => {
  const q = (globalThis as unknown as { __cutRenderQueue?: { running?: string; waiting?: string[] } }).__cutRenderQueue;
  return !!q?.running || !!q?.waiting?.length;
};

/** Writes a whole file into place: made under tmp/, then renamed (the name never holds half a file). */
async function writeWhole(dir: string, rel: string, data: Uint8Array | string): Promise<void> {
  const tmp = path.join(dir, 'tmp', `${process.pid}-${Math.random().toString(36).slice(2)}`);
  await fs.mkdir(path.dirname(tmp), { recursive: true });
  await fs.mkdir(path.join(dir, path.dirname(rel)), { recursive: true });
  await fs.writeFile(tmp, data);
  await fs.rename(tmp, path.join(dir, rel));
}

/** ffmpeg as a child of the build (stopped with it); resolves when it exits, rejects with the end of what it said. */
function ffmpeg(args: string[], timeoutMs: number): Promise<void> {
  return new Promise((resolve, reject) => {
    const p = spawn(FFMPEG, args, { env: childEnv(), stdio: ['ignore', 'ignore', 'pipe'] });
    adopt(p);
    let err = '';
    const t = setTimeout(() => p.kill('SIGKILL'), timeoutMs);
    p.stderr.on('data', (d: Buffer) => { err = (err + d.toString()).slice(-3000); });
    p.on('error', (e) => { clearTimeout(t); reject(e); });
    p.on('close', (code, sig) => { clearTimeout(t); if (code === 0) resolve(); else reject(new Error(`ffmpeg ${sig ? `stopped (${sig})` : `failed (exit ${code})`}: ${err.trim().slice(-800)}`)); });
  });
}

/** The x264 settings of every piece: the same for all, so their init parts are the same and the phone's decoder is
 *  never reset between pieces. No B-frames (a piece's first frame is shown at its first decode time, no edit list). */
const VIDEO_ENC = (fps: number) => ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '23', '-profile:v', 'high', '-level:v', '3.1', '-pix_fmt', 'yuv420p', '-bf', '0', '-g', '9999',
  '-video_track_timescale', String(fps * 1000), '-fflags', '+bitexact', '-flags:v', '+bitexact', '-map_metadata', '-1',
  '-movflags', '+frag_keyframe+empty_moov+default_base_moof', '-f', 'mp4'];

/** One piece: the 480p graph on its window, its picture cut to the piece, encoded; kept as its media and init parts. */
async function makePiece(film: FilmTarget, dir: string, plan: StreamPlan, p: PiecePlan): Promise<void> {
  if (await exists(path.join(dir, 'p', `${p.key}.json`))) return;
  const work = await fs.mkdtemp(path.join(dir, 'tmp', 'piece-'));
  try {
    const out = path.join(work, 'piece.mp4');
    const graph = await buildGraph(film, p.window.tl, 'proxy', out, work);
    // the graph's own sound (the window has none) is left out; its picture is cut to the piece's frames
    const lines = (await fs.readFile(graph.script, 'utf8')).split(';\n').filter((l) => !/\[aout\]$/.test(l.trim()));
    lines.push(`[vout]trim=start_frame=${p.window.skip}:end_frame=${p.window.skip + p.window.n},setpts=PTS-STARTPTS[vpiece]`);
    await fs.writeFile(graph.script, lines.join(';\n'));
    await ffmpeg(['-hide_banner', '-nostdin', '-y', '-v', 'error', ...graph.inputArgs, '-filter_complex_script', graph.script,
      '-map', '[vpiece]', '-an', '-r', String(plan.fps), '-frames:v', String(p.window.n), ...VIDEO_ENC(plan.fps), out], 120000);
    const { init, media } = splitFragmented(new Uint8Array(await fs.readFile(out)));
    const initKey = sha(init);
    if (!(await exists(path.join(dir, 'i', `${initKey}.mp4`)))) await writeWhole(dir, `i/${initKey}.mp4`, init);
    await writeWhole(dir, `p/${p.key}.m4s`, media);
    // the record last: a piece is there when its record is
    await writeWhole(dir, `p/${p.key}.json`, JSON.stringify({ init: initKey, codec: avcCodec(init), frames: p.window.n, bytes: media.length, format: STREAM_FORMAT }));
  } finally {
    await fs.rm(work, { recursive: true, force: true }).catch(() => undefined);
  }
}

/** The sound of the whole cut: the 480p's own sound graph (render.ts buildGraph, with the silent bed from 0), AAC 128k,
 *  as an HLS rendition of fragmented MP4 in one file with byte ranges (ffmpeg's HLS muxer). */
async function makeSound(film: FilmTarget, dir: string, plan: StreamPlan): Promise<void> {
  const key = plan.sound.key;
  if (await exists(path.join(dir, 'a', `${key}.m3u8`))) return;
  const work = await fs.mkdtemp(path.join(dir, 'tmp', 'sound-'));
  try {
    const graph = await buildGraph(film, plan.sound.tl, 'proxy', path.join(work, 'unused.mp4'), work, { bed: true });
    await ffmpeg(['-hide_banner', '-nostdin', '-y', '-v', 'error', ...graph.inputArgs, '-filter_complex_script', graph.script,
      '-map', '[vout]', '-f', 'null', '-',
      '-map', '[aout]', '-c:a', 'aac', '-b:a', '128k', '-ar', '48000', '-ac', '2', '-fflags', '+bitexact', '-map_metadata', '-1',
      '-f', 'hls', '-hls_time', '6', '-hls_playlist_type', 'vod', '-hls_segment_type', 'fmp4', '-hls_flags', 'single_file',
      '-hls_segment_filename', path.join(work, 'sound.mp4'), path.join(work, 'sound.m3u8')], 120000);
    const list = (await fs.readFile(path.join(work, 'sound.m3u8'), 'utf8')).replace(/sound\.mp4/g, `${key}.mp4`);
    // the encoder's priming skipped by the edit list (stream-mp4.ts setEditStart): the sound starts at 0, as the 480p's
    await writeWhole(dir, `a/${key}.mp4`, setEditStart(new Uint8Array(await fs.readFile(path.join(work, 'sound.mp4'))), AAC_PRIMING));
    await writeWhole(dir, `a/${key}.m3u8`, list);
  } finally {
    await fs.rm(work, { recursive: true, force: true }).catch(() => undefined);
  }
}

/** Runs `make` once for a key across every build of this server (a newer build waits for the piece an older one is
 *  making, instead of making it again). */
function once(key: string, make: () => Promise<void>): Promise<void> {
  const was = S.inflight.get(key);
  if (was) return was;
  const run = make().finally(() => S.inflight.delete(key));
  S.inflight.set(key, run);
  return run;
}

const pub = (b: Build): StreamState => {
  const { film: _f, plan: _p, procs: _q, startedAt: _s, ...rest } = b;
  void _f; void _p; void _q; void _s;
  return rest;
};
export const streamUrl = (slug: string, sid: string) => `/api/films/${encodeURIComponent(slug)}/cut/stream/${sid}/index.m3u8`;

/** What a stream of `t` would need made now: its plan, the pieces not there, whether its sound is. Nothing is made. */
export async function streamNeeds(film: FilmTarget, t: Timeline): Promise<{ plan: StreamPlan; missing: PiecePlan[]; sound: boolean }> {
  const plan = await planStream(film, t);
  const dir = dirOf(film);
  const missing: PiecePlan[] = [];
  for (const p of plan.pieces) if (!(await exists(path.join(dir, 'p', `${p.key}.json`)))) missing.push(p);
  const sound = !(await exists(path.join(dir, 'a', `${plan.sound.key}.m3u8`)));
  return { plan, missing, sound };
}

/** Starts (or finds) the stream of `t` for the film; answers at once with where it stands. A cut that still holds
 *  planned clips is refused, as the render refuses it. */
export async function startStream(film: FilmTarget, t: Timeline, opts: { go?: boolean } = {}): Promise<StreamState> {
  if (hasPlanned(t)) throw Object.assign(new Error('the cut still holds boards, planned shots or script lines: there is nothing to play as a film yet'), { status: 409 });
  const { plan, missing, sound } = await streamNeeds(film, t);
  const had = S.builds.get(`${film.slug}/${plan.sid}`);
  if (had && (had.state === 'building' || had.state === 'ready')) { S.latest.set(film.slug, plan.sid); return pub(had); }
  const guess = guessSeconds(missing.reduce((n, p) => n + p.window.n, 0), plan.fps, sound);
  if (guess > ASK_OVER && !opts.go) {
    return { sid: plan.sid, state: 'ask', percent: 0, pieces: plan.pieces.length, toMake: missing.length, soundToMake: sound, frames: plan.frames, fps: plan.fps, guess };
  }
  // an older build of this film stops at its next piece (what it is making now is kept: a newer cut may need it)
  const prev = S.latest.get(film.slug);
  const old = prev && prev !== plan.sid ? S.builds.get(`${film.slug}/${prev}`) : undefined;
  if (old?.state === 'building') old.state = 'stopped';
  const b: Build = { film: film.slug, sid: plan.sid, plan, state: 'building', percent: 0, pieces: plan.pieces.length, toMake: missing.length, soundToMake: sound,
    frames: plan.frames, fps: plan.fps, guess, procs: { children: new Set(), cancelled: false }, startedAt: Date.now() };
  S.builds.set(`${film.slug}/${plan.sid}`, b);
  S.latest.set(film.slug, plan.sid);
  // the builds of this process: only the newest few are kept in memory
  for (const k of [...S.builds.keys()].slice(0, Math.max(0, S.builds.size - 24))) if (S.builds.get(k)!.state !== 'building') S.builds.delete(k);
  void jobScope.run(b.procs, () => runBuild(film, b, missing, sound));
  return pub(b);
}

async function runBuild(film: FilmTarget, b: Build, missing: PiecePlan[], sound: boolean): Promise<void> {
  const dir = dirOf(film);
  const plan = b.plan;
  try {
    await fs.mkdir(path.join(dir, 'tmp'), { recursive: true });
    await writeWhole(dir, `plans/${plan.sid}.json`, JSON.stringify({ sid: plan.sid, fps: plan.fps, width: plan.width, height: plan.height, frames: plan.frames,
      pieces: plan.pieces.map((p) => ({ from: p.from, to: p.to, key: p.key })), sound: plan.sound.key }));
    // the pieces this stream uses count as just used (the cache keeps the newest, keepUnder)
    const now = new Date();
    await Promise.all(plan.pieces.filter((p) => !missing.includes(p)).map((p) => fs.utimes(path.join(dir, 'p', `${p.key}.json`), now, now).catch(() => undefined)));
    const total = missing.reduce((n, p) => n + p.window.n, 0);
    let done = 0;
    let soundDone = !sound;
    const share = sound ? (total ? SOUND_SHARE : 1) : 0;
    const tick = () => { b.percent = Math.min(99, Math.round(((total ? (done / total) * (1 - share) : 0) + (soundDone ? share : 0)) * 1000) / 10); };
    const soundRun = sound ? once(`a/${plan.sound.key}`, () => makeSound(film, dir, plan)).then(() => { soundDone = true; tick(); }) : Promise.resolve();
    const queue = [...missing];
    const worker = async () => {
      for (;;) {
        if (b.state !== 'building') return;
        const p = queue.shift();
        if (!p) return;
        await once(`p/${p.key}`, () => makePiece(film, dir, plan, p));
        done += p.window.n;
        tick();
        // while a cut render runs, the stream takes one ffmpeg at a time
        if (renderBusy() && queue.length) await new Promise((r) => setTimeout(r, 50));
      }
    };
    const width = renderBusy() ? 1 : 2;
    await Promise.all([soundRun, ...Array.from({ length: width }, worker)]);
    if (b.state !== 'building') return;
    // every piece there (one made by another build is checked, not assumed)
    for (const p of plan.pieces) if (!(await exists(path.join(dir, 'p', `${p.key}.json`)))) throw new Error(`piece ${p.from}–${p.to} is not there`);
    b.state = 'ready';
    b.percent = 100;
    b.seconds = Math.round((Date.now() - b.startedAt) / 100) / 10;
    b.url = streamUrl(film.slug, plan.sid);
    await keepUnder(film, plan).catch(() => undefined);
  } catch (e) {
    if (b.state === 'building') {
      b.state = b.procs.cancelled ? 'stopped' : 'failed';
      b.error = (e as Error).message.slice(0, 1500);
    }
  }
}

/** The state of a stream of this film made or being made by this server, else what its files say. */
export async function streamState(film: FilmTarget, sid: string): Promise<StreamState | undefined> {
  const b = S.builds.get(`${film.slug}/${sid}`);
  if (b) return pub(b);
  const plan = await readPlan(film, sid);
  if (!plan) return undefined;
  const dir = dirOf(film);
  for (const p of plan.pieces) if (!(await exists(path.join(dir, 'p', `${p.key}.json`)))) return undefined;
  if (!(await exists(path.join(dir, 'a', `${plan.sound}.m3u8`)))) return undefined;
  return { sid, state: 'ready', percent: 100, pieces: plan.pieces.length, toMake: 0, soundToMake: false, frames: plan.frames, fps: plan.fps, url: streamUrl(film.slug, sid) };
}

interface PlanFile { sid: string; fps: number; width: number; height: number; frames: number; pieces: { from: number; to: number; key: string }[]; sound: string }
async function readPlan(film: FilmTarget, sid: string): Promise<PlanFile | undefined> {
  if (!/^[0-9a-f]{20}$/.test(sid)) return undefined;
  try { return JSON.parse(await fs.readFile(path.join(dirOf(film), 'plans', `${sid}.json`), 'utf8')) as PlanFile; } catch { return undefined; }
}

// ---- the playlists and files (GET …/cut/stream/<path>)

const f6 = (n: number) => (Math.round(n * 1e6) / 1e6).toFixed(6);

/** The playlists of a stream: `index.m3u8` (the master: one picture rendition and the sound), `video.m3u8`. */
export async function streamPlaylist(film: FilmTarget, sid: string, name: 'index.m3u8' | 'video.m3u8'): Promise<string | undefined> {
  const plan = await readPlan(film, sid);
  if (!plan) return undefined;
  const dir = dirOf(film);
  const recs: { init: string; codec?: string; bytes: number }[] = [];
  for (const p of plan.pieces) {
    try { recs.push(JSON.parse(await fs.readFile(path.join(dir, 'p', `${p.key}.json`), 'utf8'))); } catch { return undefined; }
  }
  if (!(await exists(path.join(dir, 'a', `${plan.sound}.m3u8`)))) return undefined;
  const fps = plan.fps;
  if (name === 'index.m3u8') {
    const seconds = plan.frames / fps;
    const bytes = recs.reduce((n, r) => n + r.bytes, 0);
    const peak = Math.max(...plan.pieces.map((p, i) => (recs[i].bytes * 8) / ((p.to - p.from) / fps)));
    const avg = Math.round((bytes * 8) / seconds + 128000);
    return ['#EXTM3U', '#EXT-X-VERSION:7', '#EXT-X-INDEPENDENT-SEGMENTS',
      `#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="snd",NAME="Mix",LANGUAGE="und",DEFAULT=YES,AUTOSELECT=YES,CHANNELS="2",URI="../a/${plan.sound}.m3u8"`,
      `#EXT-X-STREAM-INF:BANDWIDTH=${Math.round(peak + 140000)},AVERAGE-BANDWIDTH=${avg},CODECS="${recs[0]?.codec ?? 'avc1.64001f'},mp4a.40.2",RESOLUTION=${plan.width}x${plan.height},FRAME-RATE=${fps.toFixed(3)},AUDIO="snd"`,
      'video.m3u8', ''].join('\n');
  }
  const target = Math.ceil(Math.max(...plan.pieces.map((p) => (p.to - p.from) / fps)));
  const out = ['#EXTM3U', '#EXT-X-VERSION:7', `#EXT-X-TARGETDURATION:${target}`, '#EXT-X-MEDIA-SEQUENCE:0', '#EXT-X-PLAYLIST-TYPE:VOD', '#EXT-X-INDEPENDENT-SEGMENTS'];
  let init = '';
  plan.pieces.forEach((p, i) => {
    // the init part is named once, and again only where a piece's differs (never, with the same settings)
    if (recs[i].init !== init) { init = recs[i].init; out.push(`#EXT-X-MAP:URI="../i/${init}.mp4"`); }
    out.push(`#EXTINF:${f6((p.to - p.from) / fps)},`, `../p/${p.key}/${p.from}.m4s`);
  });
  out.push('#EXT-X-ENDLIST', '');
  return out.join('\n');
}

/** A file of the cache, for GET: a piece's media part moved to frame `from` (stream-mp4.ts shiftDecodeTimes), an init
 *  part, the sound's playlist or file. Undefined when there is no such file. */
export async function streamFile(film: FilmTarget, kind: 'p' | 'i' | 'a', name: string, from?: number): Promise<{ file?: string; bytes?: Uint8Array; type: string } | undefined> {
  const dir = dirOf(film);
  if (kind === 'p') {
    if (!/^[0-9a-f]{20}$/.test(name) || from === undefined || !Number.isInteger(from) || from < 0) return undefined;
    const media = await fs.readFile(path.join(dir, 'p', `${name}.m4s`)).catch(() => undefined);
    if (!media) return undefined;
    // the track's clock: fps × 1000 per second (VIDEO_ENC), so one frame is 1000
    return { bytes: shiftDecodeTimes(new Uint8Array(media), from * 1000), type: 'video/iso.segment' };
  }
  if (kind === 'i') return /^[0-9a-f]{20}\.mp4$/.test(name) ? { file: path.join(dir, 'i', name), type: 'video/mp4' } : undefined;
  const m = /^([0-9a-f]{20})\.(mp4|m3u8)$/.exec(name);
  if (!m) return undefined;
  return { file: path.join(dir, 'a', name), type: m[2] === 'mp4' ? 'audio/mp4' : 'application/vnd.apple.mpegurl' };
}

/** Holds the film's cache under its size: the files used longest ago go first (a piece with its record), never one
 *  of `keep`'s; old plans and anything left in tmp/ go too. */
export async function keepUnder(film: FilmTarget, keep: StreamPlan, limitBytes = CACHE_MB() * 1024 * 1024): Promise<{ bytes: number; removed: number }> {
  const dir = dirOf(film);
  const kept = new Set<string>([...keep.pieces.map((p) => `p/${p.key}`), `a/${keep.sound.key}`]);
  const entries: { id: string; files: string[]; bytes: number; at: number }[] = [];
  const now = Date.now();
  // what is left in tmp/ by a server stopped mid-piece (older than an hour)
  for (const n of await fs.readdir(path.join(dir, 'tmp')).catch(() => [] as string[])) {
    const f = path.join(dir, 'tmp', n);
    const s = await fs.stat(f).catch(() => undefined);
    if (s && now - s.mtimeMs > 3600e3) await fs.rm(f, { recursive: true, force: true }).catch(() => undefined);
  }
  for (const sub of ['p', 'a']) {
    const by = new Map<string, { files: string[]; bytes: number; at: number }>();
    for (const n of await fs.readdir(path.join(dir, sub)).catch(() => [] as string[])) {
      const id = `${sub}/${n.replace(/\.(m4s|json|mp4|m3u8)$/, '')}`;
      const s = await fs.stat(path.join(dir, sub, n)).catch(() => undefined);
      if (!s) continue;
      const e = by.get(id) ?? { files: [], bytes: 0, at: 0 };
      e.files.push(path.join(dir, sub, n)); e.bytes += s.size; e.at = Math.max(e.at, s.atimeMs, s.mtimeMs);
      by.set(id, e);
    }
    for (const [id, e] of by) entries.push({ id, ...e });
  }
  let bytes = entries.reduce((n, e) => n + e.bytes, 0);
  let removed = 0;
  for (const e of entries.filter((x) => !kept.has(x.id)).sort((a, b) => a.at - b.at)) {
    if (bytes <= limitBytes) break;
    // the record first: a piece without its record is not there, whatever is left of it
    for (const f of e.files.sort((a, b) => Number(b.endsWith('.json') || b.endsWith('.m3u8')) - Number(a.endsWith('.json') || a.endsWith('.m3u8')))) await fs.rm(f, { force: true }).catch(() => undefined);
    bytes -= e.bytes;
    removed++;
  }
  // plans: the newest 40 are kept
  const plans = await fs.readdir(path.join(dir, 'plans')).catch(() => [] as string[]);
  if (plans.length > 40) {
    const st = await Promise.all(plans.map(async (n) => ({ n, at: (await fs.stat(path.join(dir, 'plans', n)).catch(() => undefined))?.mtimeMs ?? 0 })));
    for (const x of st.sort((a, b) => b.at - a.at).slice(40)) if (x.n !== `${keep.sid}.json`) await fs.rm(path.join(dir, 'plans', x.n), { force: true }).catch(() => undefined);
  }
  return { bytes, removed };
}

/** For scripts: wait until no stream of this process is being built. */
export async function drainStreams(): Promise<void> {
  while ([...S.builds.values()].some((b) => b.state === 'building')) await new Promise((r) => setTimeout(r, 100));
}
/** For scripts: the pids of the processes the builds have running now. */
export function streamChildPids(): number[] {
  return [...S.builds.values()].flatMap((b) => [...b.procs.children].map((p) => p.pid).filter((n): n is number => typeof n === 'number'));
}
