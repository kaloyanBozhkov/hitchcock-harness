// npx tsx scripts/cut-stream-measure.ts <film> <out dir>
// Timings for the phone's cut stream, on a real film's working cut, READ ONLY: every file this writes goes
// into <out dir> (a scratch folder, never the film). Measures: the whole 480p proxy graph as the render runs it, the
// whole-film sound mix alone (the same graph, picture dropped), and the sound encoded to AAC.
import { spawn } from 'node:child_process';
import { promises as fs } from 'node:fs';
import path from 'node:path';
import { buildGraph } from '../src/server/edit/render';
import { cutFilm } from '../src/server/edit/timeline';
import type { Timeline } from '../src/server/types';

const [slug, out] = process.argv.slice(2);
if (!slug || !out) throw new Error('usage: cut-stream-measure.ts <film> <out dir>');

const run = (args: string[]): Promise<number> => new Promise((resolve, reject) => {
  const t0 = performance.now();
  const p = spawn('/opt/homebrew/bin/ffmpeg', args, { stdio: ['ignore', 'ignore', 'pipe'] });
  let err = '';
  p.stderr.on('data', (d) => { err = (err + String(d)).slice(-2000); });
  p.on('close', (code) => (code === 0 ? resolve((performance.now() - t0) / 1000) : reject(new Error(err))));
});

async function main(): Promise<void> {
  const film = await cutFilm(slug);
  const t = JSON.parse(await fs.readFile(path.join(film.dir, 'cut', 'working.json'), 'utf8')) as Timeline;
  await fs.mkdir(out, { recursive: true });
  const say = (s: string) => console.log(s);
  say(`${slug}: ${t.tracks.map((tr) => `${tr.id} ${tr.clips.length}`).join(', ')}`);
  // 1. the whole 480p as the render makes it
  const s1 = path.join(out, 'full');
  await fs.mkdir(s1, { recursive: true });
  const g = await buildGraph(film, t, 'proxy', path.join(s1, 'proxy.mp4'), s1);
  say(`length ${g.seconds.toFixed(2)} s, ${g.frames} frames, ${g.inputs} inputs`);
  say(`whole 480p proxy: ${(await run(g.args)).toFixed(2)} s`);
  // 2. the sound alone: the same graph, the picture to the null muxer, the mix to a float WAV, then AAC
  const s2 = path.join(out, 'sound');
  await fs.mkdir(s2, { recursive: true });
  const sound: Timeline = { ...t, tracks: t.tracks.filter((tr) => tr.kind === 'audio') };
  const gs = await buildGraph(film, sound, 'proxy', path.join(s2, 'unused.mp4'), s2, { bed: true });
  const wav = path.join(s2, 'mix.wav');
  const tMix = await run(['-hide_banner', '-nostdin', '-y', '-v', 'error', ...gs.inputArgs, '-filter_complex_script', gs.script, '-map', '[vout]', '-f', 'null', '-', '-map', '[aout]', '-c:a', 'pcm_f32le', wav]);
  say(`sound mix (graph, to WAV): ${tMix.toFixed(2)} s`);
  const tAac = await run(['-hide_banner', '-nostdin', '-y', '-v', 'error', '-i', wav, '-c:a', 'aac', '-b:a', '128k', path.join(s2, 'mix.m4a')]);
  say(`sound to AAC 128k: ${tAac.toFixed(2)} s`);
  const tOne = await run(['-hide_banner', '-nostdin', '-y', '-v', 'error', ...gs.inputArgs, '-filter_complex_script', gs.script, '-map', '[vout]', '-f', 'null', '-', '-map', '[aout]', '-c:a', 'aac', '-b:a', '128k', path.join(s2, 'direct.m4a')]);
  say(`sound mix straight to AAC (one run): ${tOne.toFixed(2)} s`);
}
if (!process.env.HARNESS_STREAM_DIR) main().catch((e) => { console.error(e); process.exit(1); });

// 3. the stream itself (HARNESS_STREAM_DIR must point into <out dir>: nothing is written into the film): a first build,
// the same cut again, one clip's in point moved by a frame, a sound level changed
async function stream(): Promise<void> {
  if (!process.env.HARNESS_STREAM_DIR?.startsWith(out)) throw new Error('set HARNESS_STREAM_DIR inside the out dir');
  const S = await import('../src/server/edit/stream');
  const film = await cutFilm(slug);
  const t = JSON.parse(await fs.readFile(path.join(film.dir, 'cut', 'working.json'), 'utf8')) as Timeline;
  const time = async (what: string, tl: Timeline) => {
    const t0 = performance.now();
    const st = await S.startStream(film, tl);
    await S.drainStreams();
    const end = await S.streamState(film, st.sid);
    console.log(`${what}: ${((performance.now() - t0) / 1000).toFixed(2)} s, ${st.toMake} of ${st.pieces} pieces made, sound ${st.soundToMake ? 'made' : 'kept'} → ${end?.state}${end?.error ? ` ${end.error}` : ''}`);
  };
  await time('stream, first build', t);
  await time('stream, the same cut again', t);
  const one = structuredClone(t);
  const v = one.tracks.find((x) => x.kind === 'video')!;
  const c = v.clips[Math.floor(v.clips.length / 2)];
  c.in = Math.round((c.in + 1 / t.fps) * 1e6) / 1e6;
  await time('stream, one picture clip trimmed by a frame', one);
  const snd = structuredClone(one);
  const a = snd.tracks.find((x) => x.kind === 'audio')!;
  a.clips[0].gain = (a.clips[0].gain ?? 0) - 3;
  await time('stream, one sound level changed', snd);
  let bytes = 0;
  for (const sub of ['p', 'a', 'i']) for (const n of await fs.readdir(path.join(process.env.HARNESS_STREAM_DIR, slug, sub)).catch(() => [] as string[])) bytes += (await fs.stat(path.join(process.env.HARNESS_STREAM_DIR, slug, sub, n))).size;
  console.log(`cache: ${(bytes / 1e6).toFixed(1)} MB`);
}
if (process.env.HARNESS_STREAM_DIR) void main().then(stream).catch((e) => { console.error(e); process.exit(1); });
