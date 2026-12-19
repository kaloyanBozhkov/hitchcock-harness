// npx tsx scripts/word-subs-render-check.ts [--keep]
// Subtitles word by word through the real render path: a tiny synthetic film (black, 4 s at
// 24 fps, 1080×1920 cut) in /tmp/hh-word-subs/render-<pid>/, one two-row line with its words' times on a track set to
// word by word, rendered by render.ts buildGraph as the 480p and as the master (lossless, so frames compare exactly),
// then three frames read back: before the first word (nothing), after the first word (only it), after the last word
// (the whole line, frame for frame the same as the same line drawn whole). Also: the words land on the frames their
// steps say, and the first word's pixels are the same in every frame it shows in. Never touches a real film.
//
// Fade in: the same line on a track with `fade: true`, whole and word by word: the frames inside the fade
// are the text part way (fainter than full, brighter frame by frame), the frame after it is byte for byte the frame of
// the render without fade, and the words already shown do not change while the next one fades in.
//   --dump <file>   only the renders without fade: writes their ffmpeg arguments (scratch paths made generic), card
//                   lists and summaries to <file>, to compare with the same run on the code before the change
//   --time          also a 3-minute cut with 76 lines (and word by word, 6 words a line), 480p and master, each
//                   rendered with and without fade; prints the times (cards and ffmpeg)
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import path from 'node:path';

const FFMPEG = '/opt/homebrew/bin/ffmpeg';
const root = path.join('/tmp/hh-word-subs', `render-${process.pid}`);
const repo = path.join(root, 'repo');
const slug = 'synth';
const dir = path.join(repo, 'assets', 'films', slug);
process.env.HARNESS_FILM_REPO = repo;
process.env.HARNESS_DIR = path.join(root, 'harness');
process.env.HARNESS_NO_CUT_WATCH = '1';
const FPS = 24;
let bad = 0, n = 0;
const check = (what: string, ok: boolean, got: string) => { n++; if (!ok) bad++; console.log(`${ok ? 'ok' : 'FAIL'} · ${what} · ${got}`); };
const ff = (args: string[]): Buffer => execFileSync(FFMPEG, ['-hide_banner', '-nostdin', '-v', 'error', ...args], { maxBuffer: 1 << 30 });
const f6 = (x: number) => Math.round(x * 1e6) / 1e6;
const fr = (f: number) => f6(f / FPS);

async function main() {
  mkdirSync(path.join(dir, 'cut'), { recursive: true });
  mkdirSync(path.join(dir, 'media'), { recursive: true });
  writeFileSync(path.join(repo, 'films.txt'), `${slug}\n`);
  ff(['-f', 'lavfi', '-i', 'color=c=black:s=480x854:r=24:d=4', '-f', 'lavfi', '-i', 'sine=frequency=440:sample_rate=48000:duration=4', '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '12', '-pix_fmt', 'yuv420p', '-g', '1', '-c:a', 'pcm_s16le', '-shortest', '-y', path.join(dir, 'media', 'black.mov')]);
  const T = await import('../src/server/edit/timeline');
  const R = await import('../src/server/edit/render');
  const film = await T.cutFilm(slug);
  const text = 'Are you saying you want\nto sell your daughter away?';
  const tokens = text.split(/\s+/);
  // the line from frame 12 for 60 frames; word k at frame 6 + 4k of the line, words 3 and 4 on one frame
  const wf = [6, 10, 14, 14, 18, 22, 26, 30, 34, 38];
  const words = tokens.map((w, i) => ({ t: fr(wf[i]), text: w }));
  const line = { id: 'sub1', text, in: 0, out: fr(60), at: fr(12), words };
  const tl = (v: string, reveal?: 'words', fade?: boolean) => ({ version: v, fps: FPS, width: 1080, height: 1920, at: '2026-12-15T00:00:00Z', by: 'user', markers: [], tracks: [
    { id: 'V1', kind: 'video', name: 'Picture', clips: [{ id: 'p', src: 'media/black.mov', in: 0, out: 4, at: 0 }] },
    { id: 'C1', kind: 'captions', name: 'Subtitles', ...(reveal ? { reveal } : {}), ...(fade ? { fade } : {}), clips: [line] },
  ] });
  let k = 0;
  const render = async (raw: Record<string, unknown>, kind: 'proxy' | 'master') => {
    const { timeline: t, problems } = await T.validateTimeline(raw, film);
    if (!t) throw new Error(problems.join('; '));
    const s = path.join(root, 'scratch', String(k++));
    mkdirSync(s, { recursive: true });
    const out = path.join(s, 'out.mp4');
    const t0 = Date.now();
    const g = await R.buildGraph(film, t, kind, out, s);
    const cards = Date.now() - t0;
    const args = g.args.filter((a) => a !== '-progress' && a !== 'pipe:1');
    args.splice(args.indexOf('-crf'), 2, '-qp', '0');
    ff(args);
    return { out, summary: g.summary, cards, list: readFileSync(path.join(s, 'captions', 'list.txt'), 'utf8'), args: g.args.map((a) => a.split(s).join('<scratch>')) };
  };
  const dump = opt('--dump');
  if (dump) {
    const all: Record<string, unknown> = {};
    for (const kind of ['proxy', 'master'] as const) for (const r of ['words', 'line'] as const) {
      const x = await render(tl('v1', r === 'words' ? 'words' : undefined), kind);
      // the cards themselves by their bytes, in list order
      const cards = [...x.list.matchAll(/^file '(.+)'$/gm)].map((m) => createHash('sha1').update(readFileSync(m[1])).digest('hex').slice(0, 16));
      all[`${kind} ${r}`] = { args: x.args.map((a) => a.split(root).join('<root>')), list: x.list.split(path.dirname(path.dirname(x.out))).join('<scratch>').replace(/\/\d+\//g, '/<n>/'), cards, summary: x.summary };
    }
    writeFileSync(dump, JSON.stringify(all, null, 1));
    console.log(`dumped ${Object.keys(all).length} renders without fade to ${dump}`);
    return;
  }
  for (const kind of ['proxy', 'master'] as const) {
    const wordsR = await render(tl('v1', 'words'), kind);
    const lineR = await render(tl('v2'), kind);
    const [w, h] = kind === 'proxy' ? [480, 854] : [1080, 1920];
    const grab = (file: string, f: number): Buffer => ff(['-i', file, '-map', '0:v', '-vf', `select=eq(n\\,${f}),format=gray`, '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'gray', '-']);
    const lit = (b: Buffer) => { let c = 0; for (const x of b) if (x > 60) c++; return c; };
    const cols = (b: Buffer) => { let lo = w, hi = -1; for (let i = 0; i < b.length; i++) if (b[i] > 60) { const x = i % w; lo = Math.min(lo, x); hi = Math.max(hi, x); } return [lo, hi]; };
    check(`${kind}: the cards say word by word`, /word by word \(9 steps\)/.test(wordsR.summary.join(' ')), wordsR.summary.find((x) => x.startsWith('captions')) ?? '');
    // frames of the cut: the line at 12; word 1 at 18; words 3+4 at 26; the last at 50; the line ends at 72
    const at = (f: number) => grab(wordsR.out, f);
    const before = at(17), first = at(18), firstLate = at(21), all = at(50), whole = grab(lineR.out, 50);
    check(`${kind}: frame 17, before the first word: nothing drawn`, lit(before) === 0, `${lit(before)} lit pixels`);
    check(`${kind}: frame 18: the first word, and only it`, lit(first) > 50 && cols(first)[1] < w * 0.4, `${lit(first)} lit, columns ${cols(first).join('–')}`);
    const two = at(25), four = at(26);
    check(`${kind}: frame 26: words 3 and 4 come on the same frame (more lit than frame 25)`, lit(four) > lit(two), `${lit(two)} → ${lit(four)}`);
    check(`${kind}: frame 50, the last word: the very frame the whole line draws`, Buffer.compare(all, whole) === 0, `${lit(all)} lit / ${lit(whole)} lit`);
    let same = true;
    for (let i = 0; i < first.length; i++) if (first[i] > 200 && (firstLate[i] !== first[i] || all[i] !== first[i])) { same = false; break; }
    check(`${kind}: the first word does not move or change (frames 18, 21, 50)`, same, same ? 'its bright pixels identical' : 'differs');
    check(`${kind}: after the line, nothing`, lit(at(72)) === 0, `${lit(at(72))} lit at frame 72`);
    console.log(`  ${kind}: caption cards made in ${wordsR.cards} ms word by word, ${lineR.cards} ms whole (the graph's build, cards included)`);

    // ---- fade in
    const peak = (b: Buffer) => { let m = 0; for (const x of b) m = Math.max(m, x); return m; };
    const lineF = await render(tl('v3', undefined, true), kind);
    check(`${kind}: the cards say fading in`, /1 fading in/.test(lineF.summary.join(' ')), lineF.summary.find((x) => x.startsWith('captions')) ?? '');
    const g = (f: number) => grab(lineF.out, f), plain = (f: number) => grab(lineR.out, f);
    const p = [11, 12, 13, 14, 15].map((f) => peak(g(f)));
    const full = peak(plain(15));
    check(`${kind}: whole line, frames 12–14 inside the fade: the text part way, brighter each frame (peaks ${p.join(', ')}; full ${full})`, p[0] === peak(plain(11)) && p[1] > 0 && p[1] < p[2] && p[2] < p[3] && p[3] < full, '');
    check(`${kind}: frame 13 (0.5): the text about half as bright as full`, p[2] / full > 0.4 && p[2] / full < 0.6, `${(p[2] / full).toFixed(2)}`);
    check(`${kind}: frame 15, after the fade: byte for byte the frame without fade`, Buffer.compare(g(15), plain(15)) === 0 && Buffer.compare(g(40), plain(40)) === 0, '');
    check(`${kind}: frame 72, after the line: nothing (gone hard)`, lit(g(72)) === 0 && Buffer.compare(g(71), plain(71)) === 0, `${lit(g(72))} lit`);
    const wordsF = await render(tl('v4', 'words', true), kind);
    const wg = (f: number) => grab(wordsF.out, f);
    const w18 = wg(18), w19 = wg(19), w20 = wg(20), w21 = wg(21);
    check(`${kind}: word by word, the first word at frame 18 is part way, brighter at 19 and 20`, peak(w18) > 0 && peak(w18) < peak(w19) && peak(w19) < peak(w20) && peak(w20) < peak(first), `${peak(w18)}, ${peak(w19)}, ${peak(w20)}; full ${peak(first)}`);
    check(`${kind}: word by word, frame 21 (after its fade): byte for byte the frame without fade`, Buffer.compare(w21, at(21)) === 0, '');
    // words 3 and 4 fade in from frame 26: the first word, already shown, is the same as without fade
    const w26 = wg(26), n26 = at(26);
    let kept = true;
    for (let i = 0; i < first.length; i++) if (first[i] > 200 && w26[i] !== n26[i]) { kept = false; break; }
    check(`${kind}: word by word, at frame 26 (words 3 and 4 fading in) the first word is as it was`, kept, '');
    check(`${kind}: word by word, frame 26 is between frames 25 and 26 without fade (only the new words faint)`, lit(w26) >= lit(at(25)) && peak(w26) === peak(n26), `${lit(at(25))} ≤ ${lit(w26)}`);
    check(`${kind}: word by word, frame 50 (the last word comes) is fainter than without fade; frame 54 (its fade done) the very frame without fade`, peak(wg(50)) === peak(all) && lit(wg(50)) < lit(all) && Buffer.compare(wg(54), at(54)) === 0, `${lit(wg(50))} < ${lit(all)} lit`);
  }
  if (process.argv.includes('--time')) await timing(film, T, R);
}

/** A 3-minute cut with 76 two-second lines, rendered with and without fade: the time each takes. */
async function timing(film: Awaited<ReturnType<typeof import('../src/server/edit/timeline')['cutFilm']>>, T: typeof import('../src/server/edit/timeline'), R: typeof import('../src/server/edit/render')) {
  ff(['-f', 'lavfi', '-i', 'testsrc2=s=480x854:r=24:d=180', '-f', 'lavfi', '-i', 'sine=frequency=440:sample_rate=48000:duration=180', '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '20', '-pix_fmt', 'yuv420p', '-c:a', 'pcm_s16le', '-shortest', '-y', path.join(dir, 'media', 'long.mov')]);
  const lines = Array.from({ length: 76 }, (_, i) => {
    const text = `Line ${i + 1} says six words here,\nsix more of them.`;
    const ws = text.split(/\s+/).map((w, k) => ({ t: fr(3 + k * 4), text: w }));
    return { id: `sub${i + 1}`, text, in: 0, out: fr(48), at: fr(12 + i * 56), words: ws };
  });
  const cut = (reveal?: 'words', fade?: boolean) => ({ version: 'v9', fps: FPS, width: 1080, height: 1920, at: '2026-12-15T00:00:00Z', by: 'user', markers: [], tracks: [
    { id: 'V1', kind: 'video', name: 'Picture', clips: [{ id: 'p', src: 'media/long.mov', in: 0, out: 180, at: 0 }] },
    { id: 'C1', kind: 'captions', name: 'Subtitles', ...(reveal ? { reveal } : {}), ...(fade ? { fade } : {}), clips: lines },
  ] });
  let k = 0;
  for (const kind of ['proxy', 'master'] as const) for (const reveal of [undefined, 'words'] as const) for (const fade of [false, true]) {
    const { timeline: t, problems } = await T.validateTimeline(cut(reveal, fade), film);
    if (!t) throw new Error(problems.join('; '));
    const s = path.join(root, 'time', String(k++));
    mkdirSync(s, { recursive: true });
    const t0 = Date.now();
    const g = await R.buildGraph(film, t, kind, path.join(s, 'out.mp4'), s);
    const t1 = Date.now();
    ff(g.args.filter((a) => a !== '-progress' && a !== 'pipe:1'));
    const t2 = Date.now();
    const cards = readFileSync(path.join(s, 'captions', 'list.txt'), 'utf8').split('\n').filter((l) => l.startsWith('file ')).length;
    console.log(`  time · ${kind} · ${reveal === 'words' ? 'word by word' : 'whole lines'} · ${fade ? 'fade in' : 'no fade'}: cards ${t1 - t0} ms, ffmpeg ${t2 - t1} ms, total ${t2 - t0} ms (${cards} list entries)`);
  }
}

function opt(k: string): string | undefined { const i = process.argv.indexOf(k); return i >= 0 ? process.argv[i + 1] : undefined; }

main().then(() => {
  console.log(`${n - bad} of ${n} passed${process.argv.includes('--keep') ? ` (kept ${root})` : ''}`);
  if (!process.argv.includes('--keep')) rmSync(root, { recursive: true, force: true });
  process.exit(bad ? 1 : 0);
}).catch((e) => { console.log(`FAIL · ${(e as Error).message}`); process.exit(1); });
