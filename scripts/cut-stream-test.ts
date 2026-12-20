// npx tsx scripts/cut-stream-test.ts
// The phone's cut stream (src/server/edit/stream.ts) on a tiny synthetic film built in a temp folder and
// deleted after: the plan (pieces to the frame), the pieces against the 480p render of the same cut frame by frame,
// keyframes at every piece's start, one init part, the sound's length and sync, the playlists served over HTTP and read
// by ffprobe/ffmpeg, the cache (one clip changed: exactly its piece made again; a ripple: the pieces reused), the size
// bound. One line per check; exits non-zero on the first failure. Never touches a real film.
import { execFileSync, spawn } from 'node:child_process';
import { mkdtempSync, rmSync, mkdirSync, writeFileSync, readFileSync, readdirSync } from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';

const FFMPEG = '/opt/homebrew/bin/ffmpeg';
const FFPROBE = '/opt/homebrew/bin/ffprobe';
const root = mkdtempSync(path.join(os.tmpdir(), 'cut-stream-test-'));
const repo = path.join(root, 'repo');
const slug = 'synth';
const dir = path.join(repo, 'assets', 'films', slug);
process.env.HARNESS_FILM_REPO = repo;
process.env.HARNESS_DIR = path.join(root, 'harness');
process.env.HARNESS_NO_CUT_WATCH = '1';
delete process.env.HARNESS_STREAM_DIR;

const W = 480, H = 854, FPS = 24, SR = 48000;
let checks = 0;
const t0 = Date.now();
function check(what: string, ok: boolean, got: string): void {
  checks++;
  console.log(`${ok ? 'ok' : 'FAIL'} · ${what} · ${got}`);
  if (!ok) throw new Error(`failed: ${what}`);
}
const ff = (args: string[]): Buffer => execFileSync(FFMPEG, ['-hide_banner', '-nostdin', '-v', 'error', ...args], { maxBuffer: 1 << 30 });

function makeMedia(): void {
  const m = path.join(dir, 'media');
  mkdirSync(m, { recursive: true });
  const vid = (name: string, src: string, secs: number, hz: number): void => {
    ff(['-f', 'lavfi', '-i', `${src}${src.includes('=') ? ':' : '='}s=${W}x${H}:r=${FPS}:d=${secs}`, '-f', 'lavfi', '-i', `sine=frequency=${hz}:sample_rate=${SR}:duration=${secs}`,
      '-af', 'aformat=channel_layouts=stereo', '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '12', '-pix_fmt', 'yuv420p', '-g', '1', '-c:a', 'pcm_s16le', '-shortest', '-y', path.join(m, name)]);
  };
  vid('pattern.mov', 'testsrc2', 6, 440);
  vid('red.mov', 'color=c=0xC02020', 5, 660);
  vid('blue.mov', 'testsrc', 12, 880);
  vid('green.mov', 'color=c=0x20B040', 5, 990);
  vid('half.mov', 'color=c=white', 4, 550);
  // the music: a click every half second, to measure where the sound sits
  ff(['-f', 'lavfi', '-i', `aevalsrc=exprs='if(lt(mod(t,0.5),0.004),0.8,0)':s=${SR}:d=30`, '-af', 'aformat=channel_layouts=stereo', '-c:a', 'pcm_s16le', '-y', path.join(m, 'clicks.wav')]);
}

type Clip = Record<string, unknown> & { id: string; in: number; out: number; at: number };
const f6 = (n: number): number => Math.round(n * 1e6) / 1e6;
const fr = (n: number): number => f6(n / FPS);
const M = (n: string): string => `media/${n}`;
function cut(shift = 0, change: (t: { tracks: { id: string; clips: Clip[] }[] }) => void = () => {}): Record<string, unknown> {
  const s = (x: number) => f6(x + shift);
  const t = { version: 'v1', fps: FPS, width: 1080, height: 1920, at: '2026-12-04T00:00:00.000Z', markers: [], tracks: [
    { id: 'V1', kind: 'video', name: 'Picture', clips: [
      { id: 'c1', src: M('pattern.mov'), in: 1, out: 4, at: s(0), fadeIn: 0.5 },
      { id: 'c2', src: M('red.mov'), in: 1, out: 3, at: s(3), speed: 1.25 },
      { id: 'c3', src: M('blue.mov'), in: 0.5, out: 9.5, at: s(fr(110)), dissolve: 0.5, flip: 'h' },
      { id: 'c4', src: M('green.mov'), in: 0, out: 2, at: s(15), fadeOut: 1 },
    ] as Clip[] },
    { id: 'V2', kind: 'video', name: 'Inserts', clips: [{ id: 'i1', src: M('half.mov'), in: 0, out: 1.5, at: s(1), fadeIn: 0.5, fadeOut: 0.5 }] as Clip[] },
    { id: 'C1', kind: 'captions', name: 'Subtitles', clips: [
      { id: 'l1', text: 'Hello there', in: 0, out: 1.5, at: s(0.5) },
      { id: 'l2', text: 'Across the cut', in: 0, out: 2, at: s(4) },
    ] as Clip[] },
    { id: 'A1', kind: 'audio', name: 'Dialogue', clips: [
      { id: 'c1a', src: M('pattern.mov'), in: 1, out: 4, at: s(0) },
      { id: 'c3a', src: M('blue.mov'), in: 0.5, out: 9.5, at: s(fr(110)) },
    ] as Clip[] },
    { id: 'A2', kind: 'audio', name: 'Music', clips: [{ id: 'm1', src: M('clicks.wav'), in: 0, out: 17, at: s(0), gain: -6 }] as Clip[] },
  ] };
  change(t);
  return t;
}

const frameCount = (file: string): number => Number(execFileSync(FFPROBE, ['-v', 'error', '-count_frames', '-select_streams', 'v:0', '-show_entries', 'stream=nb_read_frames', '-of', 'csv=p=0', file]).toString().trim());
const SW = 48, SH = 86;
function frames(file: string): Uint8Array[] {
  const buf = ff(['-i', file, '-map', '0:v', '-vf', `scale=${SW}:${SH}:flags=area`, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']);
  const n = SW * SH * 3;
  const out: Uint8Array[] = [];
  for (let i = 0; i + n <= buf.length; i += n) out.push(buf.subarray(i, i + n));
  return out;
}
const mad = (a: Uint8Array, b: Uint8Array): number => { let s = 0; for (let i = 0; i < a.length; i++) s += Math.abs(a[i] - b[i]); return s / a.length; };
function pcm(file: string, stream = '0:a'): Float32Array {
  const buf = ff(['-i', file, '-map', stream, '-ac', '1', '-ar', String(SR), '-f', 'f32le', '-']);
  return new Float32Array(buf.buffer, buf.byteOffset, buf.length / 4);
}
/** The sample of each click (a jump over 0.3 after quiet). */
function clicks(x: Float32Array): number[] {
  const out: number[] = [];
  let quiet = 0;
  for (let i = 0; i < x.length; i++) {
    if (Math.abs(x[i]) > 0.25 && quiet > 2000) { out.push(i); quiet = 0; } else if (Math.abs(x[i]) < 0.05) quiet++; else quiet = 0;
  }
  return out;
}

async function main(): Promise<void> {
  makeMedia();
  mkdirSync(path.join(dir, 'cut'), { recursive: true });
  writeFileSync(path.join(dir, 'cut', 'v1.json'), JSON.stringify(cut()));
  const { cutFilm, validateTimeline } = await import('../src/server/edit/timeline');
  const { planStream, MAX_PIECE } = await import('../src/server/edit/stream-plan');
  const S = await import('../src/server/edit/stream');
  const { buildGraph } = await import('../src/server/edit/render');
  const { decodeTimes, splitFragmented } = await import('../src/server/edit/stream-mp4');
  const film = await cutFilm(slug);
  const tlOf = async (raw: unknown) => {
    const v = await validateTimeline(raw, film);
    if (!v.timeline) throw new Error(v.problems.join('; '));
    return v.timeline;
  };
  const tl = await tlOf(cut());
  const sdir = path.join(dir, 'cut', 'stream.nosync');

  // ---- the plan
  const plan = await planStream(film, tl);
  const sum = plan.pieces.reduce((n, p) => n + (p.to - p.from), 0);
  check('the pieces cover the cut to the frame, in order, without a gap', sum === plan.frames && plan.pieces.every((p, i) => p.from === (i ? plan.pieces[i - 1].to : 0)), `${plan.pieces.length} pieces, ${sum} of ${plan.frames} frames: ${plan.pieces.map((p) => `${p.from}-${p.to}`).join(' ')}`);
  check(`no piece longer than ${MAX_PIECE} s`, plan.pieces.every((p) => p.to - p.from <= MAX_PIECE * FPS), `longest ${Math.max(...plan.pieces.map((p) => p.to - p.from))} frames`);
  check('the 9 s clip is two pieces, the gap one, every clip its own', plan.pieces.length === 6, `${plan.pieces.length}`);

  // ---- the first build
  let t1 = Date.now();
  const again = await planStream(film, tl);
  check('the same cut planned twice has the same name and keys', again.sid === plan.sid && again.sound.key === plan.sound.key, `${again.sid} ${plan.sid}`);
  const st = await S.startStream(film, tl);
  check('a first build makes every piece and the sound', st.sid === plan.sid && st.toMake === plan.pieces.length && st.soundToMake, `${st.sid} ${plan.sid} toMake ${st.toMake}, sound ${st.soundToMake}`);
  await S.drainStreams();
  const ready = await S.streamState(film, plan.sid);
  check('the stream is ready', ready?.state === 'ready' && !!ready.url, `${ready?.state} ${ready?.error ?? ''} in ${Date.now() - t1} ms`);
  const inits = readdirSync(path.join(sdir, 'i'));
  check('every piece has the same init part (one codec header for the stream)', inits.length === 1, inits.join(', '));
  check('the build wrote nothing outside cut/stream.nosync (no version, no render)', readdirSync(path.join(dir, 'cut')).sort().join(',') === 'stream.nosync,v1.json', readdirSync(path.join(dir, 'cut')).join(','));

  // ---- the stream assembled as a player reads it: the init, then each piece moved to its place
  const video = await S.streamPlaylist(film, plan.sid, 'video.m3u8');
  const master = await S.streamPlaylist(film, plan.sid, 'index.m3u8');
  const extinf = [...(video ?? '').matchAll(/#EXTINF:([\d.]+),/g)].map((m) => Number(m[1]));
  const listed = extinf.reduce((a, b) => a + b, 0);
  check('the playlist\'s durations add up to the cut\'s length to the frame', Math.abs(listed * FPS - plan.frames) < 0.01 && extinf.every((d, i) => Math.abs(d * FPS - (plan.pieces[i].to - plan.pieces[i].from)) < 1e-3), `${listed.toFixed(6)} s = ${(listed * FPS).toFixed(3)} frames of ${plan.frames}`);
  check('the master names the codec, the size and the sound rendition', /CODECS="avc1\.[0-9a-f]{6},mp4a\.40\.2"/.test(master ?? '') && /RESOLUTION=480x854/.test(master ?? '') && /TYPE=AUDIO/.test(master ?? ''), (master ?? '').split('\n').filter((l) => l.startsWith('#EXT-X-STREAM-INF')).join(''));
  const parts: Uint8Array[] = [readFileSync(path.join(sdir, 'i', inits[0]))];
  let ok = true;
  for (const p of plan.pieces) {
    const f = await S.streamFile(film, 'p', p.key, p.from);
    const times = decodeTimes(f!.bytes!);
    if (times[0] !== p.from * 1000) ok = false;
    parts.push(f!.bytes!);
  }
  check('each piece served starts at its own place on the stream\'s clock (tfdt = frame × 1000)', ok, plan.pieces.map((p) => p.from * 1000).join(', '));
  const whole = path.join(root, 'assembled.mp4');
  writeFileSync(whole, Buffer.concat(parts));
  check('the assembled picture has exactly the cut\'s frames', frameCount(whole) === plan.frames, `${frameCount(whole)} of ${plan.frames}`);
  const keys = execFileSync(FFPROBE, ['-v', 'error', '-select_streams', 'v:0', '-show_entries', 'frame=key_frame', '-of', 'csv=p=0', whole]).toString().trim().split('\n').map((x) => x.trim().startsWith('1'));
  check('every piece starts on a keyframe', plan.pieces.every((p) => keys[p.from]), plan.pieces.map((p) => `${p.from}:${keys[p.from] ? 'key' : 'NOT'}`).join(' '));

  // ---- against the 480p render of the same cut, frame by frame
  const work = path.join(root, 'proxy');
  mkdirSync(work, { recursive: true });
  const g = await buildGraph(film, tl, 'proxy', path.join(work, 'proxy.mp4'), work);
  execFileSync(FFMPEG, g.args, { maxBuffer: 1 << 26 });
  const A = frames(whole), B = frames(path.join(work, 'proxy.mp4'));
  const diffs = A.map((f, i) => (B[i] ? mad(f, B[i]) : 255));
  const worst = diffs.reduce((w, d, i) => (d > diffs[w] ? i : w), 0);
  check('the stream\'s frames are the 480p render\'s, frame for frame (mean difference per frame, of 255)', A.length === B.length && diffs[worst] < 4, `${A.length} vs ${B.length} frames, worst ${diffs[worst].toFixed(2)} at frame ${worst}`);
  // off by one frame would show: at the cut from red to the dissolve and at the green clip, the neighbours differ a lot
  const shifted = A.slice(1).map((f, i) => mad(f, B[i]));
  check('a one-frame slip would be seen (the check can tell)', Math.max(...shifted) > 20, `max ${Math.max(...shifted).toFixed(1)} when slipped by one`);

  // ---- the sound
  const snd = readFileSync(path.join(sdir, 'a', `${plan.sound.key}.m3u8`), 'utf8');
  const sndFile = path.join(sdir, 'a', `${plan.sound.key}.mp4`);
  const secs = Number(execFileSync(FFPROBE, ['-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', sndFile]).toString());
  check('the sound lasts as long as the cut (to an AAC frame)', Math.abs(secs - plan.frames / FPS) <= 1024 / SR + 1e-3, `${secs} s, the cut ${(plan.frames / FPS).toFixed(4)} s`);
  check('the sound\'s playlist is in byte ranges of one file', /#EXT-X-BYTERANGE/.test(snd) && /#EXT-X-MAP:URI="[0-9a-f]{20}\.mp4"/.test(snd), snd.split('\n').slice(0, 7).join(' | '));
  const sp = pcm(sndFile), pp = pcm(path.join(work, 'proxy.mp4'));
  // the lag at which the stream's sound best matches the 480p's, over its first 3 s
  let best = 0, bestC = -Infinity;
  for (let lag = -1500; lag <= 1500; lag++) {
    let c = 0;
    for (let i = 2000; i < 3 * SR; i += 3) c += sp[i + lag] * pp[i];
    if (c > bestC) { bestC = c; best = lag; }
  }
  check('the sound sits where the 480p\'s does (no priming delay: best match at a lag of 0 samples)', best === 0, `best lag ${best} samples`);
  const cl = clicks(sp).filter((i) => i > 13.7 * SR && i < 16.9 * SR), pcl = clicks(pp).filter((i) => i > 13.7 * SR && i < 16.9 * SR);
  check('the music\'s clicks after the dialogue are at the 480p\'s samples (±1 ms), late in the film', cl.length >= 2 && cl.length === pcl.length && cl.every((x, i) => Math.abs(x - pcl[i]) <= 48), `${cl.length} clicks, ${cl.map((x, i) => x - pcl[i]).join(',')}`);
  check('the decoded sound lasts the cut\'s length (its last AAC frame padded: under 1024 samples more)', sp.length / SR - plan.frames / FPS >= 0 && sp.length / SR - plan.frames / FPS < 1024 / SR, `${(sp.length / SR).toFixed(4)} s`);

  // ---- over HTTP, as the phone reads it (the route's own functions)
  const server = http.createServer(async (req, res) => {
    const u = new URL(req.url ?? '', 'http://x');
    const seg = u.pathname.split('/').filter(Boolean);
    try {
      if (seg.length === 2 && /\.m3u8$/.test(seg[1]) && seg[0] !== 'a') {
        const text = await S.streamPlaylist(film, seg[0], seg[1] as 'index.m3u8');
        if (!text) { res.writeHead(404).end(); return; }
        res.writeHead(200, { 'content-type': 'application/vnd.apple.mpegurl' }).end(text);
        return;
      }
      const f = seg[0] === 'p' ? await S.streamFile(film, 'p', seg[1], Number(seg[2]?.replace(/\.m4s$/, ''))) : await S.streamFile(film, seg[0] as 'i' | 'a', seg[1]);
      if (!f) { res.writeHead(404).end(); return; }
      const body = f.bytes ?? readFileSync(f.file!);
      const r = /^bytes=(\d+)-(\d*)$/.exec(String(req.headers.range ?? ''));
      if (r) {
        const a = Number(r[1]), b = r[2] ? Number(r[2]) : body.length - 1;
        res.writeHead(206, { 'content-type': f.type, 'accept-ranges': 'bytes', 'content-range': `bytes ${a}-${b}/${body.length}` }).end(Buffer.from(body.subarray(a, b + 1)));
      } else res.writeHead(200, { 'content-type': f.type, 'accept-ranges': 'bytes' }).end(Buffer.from(body));
    } catch (e) { res.writeHead(500).end(String(e)); }
  });
  await new Promise<void>((r) => server.listen(0, '127.0.0.1', () => r()));
  const port = (server.address() as { port: number }).port;
  const url = `http://127.0.0.1:${port}/${plan.sid}/index.m3u8`;
  // run apart (async): the HTTP server answering it is in this process
  const runAsync = (bin: string, args: string[]) => new Promise<{ status: number | null; stdout: string; stderr: string }>((resolve) => {
    const p = spawn(bin, args);
    let stdout = '', stderr = '';
    p.stdout.on('data', (d) => { stdout += String(d); });
    p.stderr.on('data', (d) => { stderr += String(d); });
    p.on('close', (status) => resolve({ status, stdout, stderr }));
  });
  const pr = await runAsync(FFPROBE, ['-v', 'error', '-count_frames', '-show_entries', 'stream=codec_type,codec_name,width,height,nb_read_frames:format=duration', '-of', 'json', url]);
  const probe = pr.stdout;
  if (pr.stderr.trim()) console.log(`  (ffprobe said: ${pr.stderr.trim().split("\n").slice(0, 3).join(" | ")})`);
  const pj = JSON.parse(probe.slice(probe.indexOf('{'))) as { streams: { codec_type: string; codec_name: string; width?: number; nb_read_frames?: string }[]; format: { duration: string } };
  const pv = pj.streams.find((s) => s.codec_type === 'video'), pa = pj.streams.find((s) => s.codec_type === 'audio');
  check('ffprobe reads the HLS stream: H.264 480 wide, AAC, the cut\'s frames', pv?.codec_name === 'h264' && pv.width === 480 && pa?.codec_name === 'aac' && Number(pv.nb_read_frames) === plan.frames, `video ${pv?.codec_name} ${pv?.width} ${pv?.nb_read_frames} frames, audio ${pa?.codec_name}, ${pj.format.duration} s`);
  const dec = await runAsync(FFMPEG, ['-hide_banner', '-nostdin', '-v', 'warning', '-i', url, '-map', '0', '-f', 'null', '-']);
  // ffmpeg's HTTP reader asks for the sound's last byte range twice on one connection and says "Unexpected offset"
  // (its own reuse of the connection; the bytes it then reads are right: the decoded sound is counted below)
  const warn = dec.stderr.split('\n').filter((l) => l.trim() && !/Opening|Skip|hls @|Unexpected offset/.test(l));
  check('ffmpeg decodes the whole HLS stream without a warning', dec.status === 0 && !warn.length, warn.slice(0, 3).join(' | ') || 'clean');
  const viaHttp = await runAsync(FFMPEG, ['-hide_banner', '-nostdin', '-v', 'error', '-i', url, '-map', '0:a', '-ac', '1', '-ar', String(SR), '-f', 'f32le', path.join(root, 'http.pcm')]);
  const hp = new Float32Array(readFileSync(path.join(root, 'http.pcm')).buffer.slice(0));
  let same = viaHttp.status === 0 && Math.abs(hp.length - sp.length) <= 1024;
  for (let i = 0; same && i < Math.min(hp.length, sp.length); i += 97) if (Math.abs(hp[i] - sp[i]) > 1e-4) same = false;
  check('the sound read over HTTP through the playlists is the sound file\'s, sample for sample', same, `${hp.length} samples over HTTP, ${sp.length} from the file`);
  server.close();

  // ---- the cache: one clip changed, then the whole cut moved
  const changed = await tlOf(cut(0, (t) => { (t.tracks[0].clips[3] as Clip).fadeOut = 0.5; }));
  const n1 = await S.streamNeeds(film, changed);
  check('one picture clip changed (the green clip\'s fade): exactly its piece is made again, the sound kept', n1.missing.length === 1 && n1.missing[0].from === plan.pieces[plan.pieces.length - 1].from && !n1.sound, `missing ${n1.missing.map((p) => `${p.from}-${p.to}`).join(' ')}, sound ${n1.sound}`);
  t1 = Date.now();
  const st2 = await S.startStream(film, changed);
  await S.drainStreams();
  const ms = Date.now() - t1;
  check('…and the stream of the changed cut is ready', (await S.streamState(film, st2.sid))?.state === 'ready', `${ms} ms from the change to the playlist`);
  const gain = await tlOf(cut(0, (t) => { (t.tracks[3].clips[0] as Clip).gain = -3; }));
  const n2 = await S.streamNeeds(film, gain);
  check('a sound level changed: no piece made again, only the sound', n2.missing.length === 0 && n2.sound, `missing ${n2.missing.length}, sound ${n2.sound}`);
  const marked = await tlOf({ ...cut(), markers: [{ at: 2, text: 'a note', by: 'user' }] });
  check('a marker added (a note): the same stream, nothing to make', (await planStream(film, marked)).sid === plan.sid, 'same sid');
  const moved = await tlOf(cut(1));
  const n3 = await S.streamNeeds(film, moved);
  check('the whole cut moved one second later: only the new black second is made, every piece reused', n3.missing.length === 1 && n3.missing[0].from === 0 && n3.missing[0].to === FPS && n3.sound, `missing ${n3.missing.map((p) => `${p.from}-${p.to}`).join(' ')}, sound ${n3.sound}`);

  // ---- the size bound
  const { keepUnder } = S;
  const before = readdirSync(path.join(sdir, 'p')).length;
  const r = await keepUnder(film, plan, 1);
  const after = readdirSync(path.join(sdir, 'p')).filter((n) => n.endsWith('.json')).map((n) => n.replace('.json', ''));
  check('past the size bound the old files go and the kept stream\'s stay', plan.pieces.every((p) => after.includes(p.key)) && after.length === plan.pieces.length && r.removed >= 1, `${before / 2} pieces before, ${after.length} after, ${r.removed} removed`);

  // ---- the player's watch (components/edit/streamWatch.ts): when a stream made does not play, the phone falls back
  const { streamTrouble, START_MS, STALL_MS } = await import('../src/components/edit/streamWatch');
  const base = { readyState: 4, everPlayable: true, stuckMs: 0, aheadS: 3, ended: false };
  check('the watch: an element error ends the stream', !!streamTrouble({ ...base, error: 4 }), String(streamTrouble({ ...base, error: 4 })));
  check('the watch: no playable state within the start time of a press ends it, not before',
    !streamTrouble({ ...base, readyState: 1, everPlayable: false, sincePlay: START_MS - 100 }) && !!streamTrouble({ ...base, readyState: 1, everPlayable: false, sincePlay: START_MS }), `${START_MS} ms`);
  check('the watch: a clock still for the stall time with nothing loaded ends it; with data ahead, or ended, it does not',
    !!streamTrouble({ ...base, stuckMs: STALL_MS, aheadS: 0 }) && !streamTrouble({ ...base, stuckMs: STALL_MS - 100, aheadS: 0 }) && !streamTrouble({ ...base, stuckMs: STALL_MS, aheadS: 2 }) && !streamTrouble({ ...base, stuckMs: STALL_MS, aheadS: 0, ended: true }), `${STALL_MS} ms`);
  check('the watch: paused and never pressed, nothing is judged', !streamTrouble({ ...base, readyState: 1, everPlayable: false }), 'fine');

  // a split check that it refuses a file that is not fragmented
  let threw = false;
  try { splitFragmented(new Uint8Array(readFileSync(path.join(work, 'proxy.mp4')))); } catch { threw = true; }
  check('a plain MP4 is refused as a piece', threw, String(threw));
}

main().then(() => {
  console.log(`${checks} checks passed in ${((Date.now() - t0) / 1000).toFixed(1)} s`);
  rmSync(root, { recursive: true, force: true });
  process.exit(0);
}, (e) => {
  console.error(e);
  console.log(`kept for a look: ${root}`);
  process.exit(1);
});
