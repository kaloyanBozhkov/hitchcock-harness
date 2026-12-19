// npx tsx scripts/cleaned-dialogue-test.ts
// The cleaned dialogue (components/edit/cleaned.ts). On a synthetic
// film in a temp folder (deleted after; never a real film): Alma's drop of a whole-clip clean and of a part (the shot
// split, the piece muted) is taken through the real drop path, and what is inconsistent is refused in words; the render
// (the 480p's graph, which the master and the stems share for sound) mixes the cleaned clip in place of the muted
// original, measured with ffmpeg, and the stems' "dialogue only" does the same; "Hear it in the film" too. On the page's
// model: a move, trim, split, roll, speed change and delete of the shot keep the pair; deleting only the cleaned clip or
// its track unmutes the original; the one-press swap; another take put in (the menu's replace and the Takes view's
// Use) takes the cleaned clip off, unmutes the new sound and marks it; the track stays under its own; the dialogue in
// use for the subtitles' list and the stems; an old-style cut (Dialogue repointed at the cleaned file) unchanged.
// One line per check.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync, existsSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import type { Timeline, TimelineClip, TimelineTrack } from '../src/server/types';

const FFMPEG = process.env.HARNESS_FFMPEG || 'ffmpeg';
const root = mkdtempSync(path.join(os.tmpdir(), 'cleaned-dialogue-test-'));
const repo = path.join(root, 'repo');
const slug = 'synth';
const dir = path.join(repo, 'assets', 'films', slug);
process.env.HARNESS_FILM_REPO = repo;
process.env.HARNESS_DIR = path.join(root, 'harness');
process.env.HARNESS_NO_CUT_WATCH = '1';
delete process.env.HARNESS_AUTO_480P;
const SR = 48000;

let n = 0;
const ok = async (what: string, f: () => void | Promise<void>) => { await f(); n++; console.log(`ok · ${what}`); };

const F = `assets/films/${slug}`;
const TAKE = `${F}/media/take.mp4`, TAKE2 = `${F}/media/take2.mp4`, CLEAN = `${F}/audio/cleaned/take-demucs.wav`;
const shot = (id: string, src: string, inn: number, out: number, at: number, extra: Partial<TimelineClip> = {}): TimelineClip =>
  ({ id, src, in: inn, out, at, label: `S1 · take 1 · shot ${inn < 2 ? 1 : 2}`, takeRef: { scene: 'S1', take: 'take 1' }, ...extra });
/** The film before any clean: S1 take 1 in two shots (0–2 s, 2–6 s), each with its sound on A1; effects on A2. */
const plain = (): Timeline => ({
  version: 'v1', fps: 24, width: 480, height: 854, at: '2026-11-28T00:00:00Z', markers: [{ at: 5, text: 'here' }],
  tracks: [
    { id: 'V1', kind: 'video', name: 'Picture', clips: [shot('c1', TAKE, 0, 2, 0), shot('c2', TAKE, 2, 6, 2)] },
    { id: 'A1', kind: 'audio', name: 'Dialogue', clips: [shot('c1a', TAKE, 0, 2, 0), shot('c2a', TAKE, 2, 6, 2)] },
    { id: 'A2', kind: 'audio', name: 'Effects', clips: [] },
  ],
});
const T = (tl: Timeline, id: string) => tl.tracks.find((t) => t.id === id)!;
const C = (tl: Timeline, t: string, id: string) => T(tl, t).clips.find((c) => c.id === id);
const cleanTrack = (clips: TimelineClip[]): TimelineTrack => ({ id: 'A4', kind: 'audio', name: 'Dialogue demucsed', cleanedFrom: 'A1', clips });
/** A whole-clip clean of shot 1: its cleaned clip on A4 under A1, the original muted. */
function wholeClean(tl0: Timeline): Timeline {
  const tl = JSON.parse(JSON.stringify(tl0)) as Timeline;
  C(tl, 'A1', 'c1a')!.muted = true;
  const i = tl.tracks.findIndex((t) => t.id === 'A1');
  tl.tracks.splice(i + 1, 0, cleanTrack([{ ...C(tl, 'A1', 'c1a')!, id: 'c1a-clean', src: CLEAN, muted: undefined, label: 'S1 · take 1 · shot 1 · demucsed' }]));
  delete C(tl, 'A4', 'c1a-clean')!.muted;
  return tl;
}

async function main(): Promise<void> {
  // ---- media: a take (black picture, a 220 Hz voice), another take, and the cleaned file (the same voice 20 dB down)
  mkdirSync(path.join(dir, 'media'), { recursive: true });
  mkdirSync(path.join(dir, 'audio', 'cleaned'), { recursive: true });
  mkdirSync(path.join(dir, 'cut', 'renders'), { recursive: true });
  writeFileSync(path.join(repo, 'films.txt'), `${slug}\n`);
  const take = (file: string, hz: number) => execFileSync(FFMPEG, ['-hide_banner', '-v', 'error', '-f', 'lavfi', '-i', 'color=c=black:s=480x854:r=24:d=6', '-f', 'lavfi', '-i', `sine=frequency=${hz}:sample_rate=${SR}:duration=6`,
    '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-y', file]);
  take(path.join(dir, 'media', 'take.mp4'), 220);
  take(path.join(dir, 'media', 'take2.mp4'), 330);
  execFileSync(FFMPEG, ['-hide_banner', '-v', 'error', '-f', 'lavfi', '-i', `sine=frequency=220:sample_rate=${SR}:duration=6`, '-af', 'volume=-20dB,aformat=channel_layouts=stereo', '-c:a', 'pcm_s16le', '-y', path.join(dir, 'audio', 'cleaned', 'take-demucs.wav')]);
  writeFileSync(path.join(dir, 'cut', 'v1.json'), JSON.stringify(plain(), null, 1) + '\n');

  const Tl = await import('../src/server/edit/timeline');
  const Drop = await import('../src/server/edit/alma-drop');
  const Wk = await import('../src/server/edit/working');
  const Cl = await import('../src/components/edit/cleaned');
  const M = await import('../src/components/edit/model');
  const Sh = await import('../src/components/edit/shots');
  const RO = await import('../src/server/edit/render-options');
  const L = await import('../src/components/edit/left');
  const H = await import('../src/components/feed/hearIt');
  const film = await Tl.cutFilm(slug);

  // ---- Alma's drop, through the real path (cut/alma/<name>.json → takeIn → the answer)
  let stamp = 0;
  const drop = async (tracks: TimelineTrack[], note: string) => {
    const w = (JSON.parse(readFileSync(path.join(dir, 'cut', 'working.json'), 'utf8')) as { rev: number });
    const name = `20261128-1000${String(stamp++).padStart(2, '0')}.json`;
    const f = path.join(dir, 'cut', 'alma', name);
    mkdirSync(path.dirname(f), { recursive: true });
    writeFileSync(f, JSON.stringify({ basedOnRev: w.rev, note, tracks, markers: plain().markers }));
    return (await Drop.takeIn(film, f)).answer!;
  };
  const working = async (): Promise<Timeline> => { const w = (await Wk.ensureWorking(Wk.diskStore(film)))!; return { ...plain(), tracks: w.working.tracks, markers: w.working.markers } as Timeline; };
  await Wk.ensureWorking(Wk.diskStore(film));   // the working cut, seeded from v1

  await ok('a whole-clip clean is taken: one step, one version; the original keeps its file, muted, the cleaned clip over it on A4', async () => {
    const a = await drop(wholeClean(plain()).tracks, 'S1 shot 1 demucsed on A4 Dialogue demucsed, the original muted under it');
    assert.equal(a.taken, true, JSON.stringify(a));
    const w = await working();
    assert.equal(C(w, 'A1', 'c1a')!.src, TAKE);
    assert.equal(C(w, 'A1', 'c1a')!.muted, true);
    assert.equal(T(w, 'A4').cleanedFrom, 'A1');
    assert.deepEqual(Cl.cleanedPairs(w).map((p) => `${p.cleaned.clipId}>${p.original.clipId}`), ['c1a-clean>c1a']);
  });

  await ok('a clean of part of a shot is taken: the shot split at its edges (picture and sound, ⌘B), the middle piece muted under its cleaned clip, the rest as it was', async () => {
    let w = await working();
    // the page's own split, twice, at 3 s and 4 s (frames 72 and 96): the picture and its sound together
    w = M.splitClip(w, { trackId: 'A1', clipId: 'c2a' }, 72)!.tl;
    const mid = T(w, 'A1').clips.find((c) => c.at === 3)!;
    w = M.splitClip(w, { trackId: 'A1', clipId: mid.id }, 96)!.tl;
    const piece = T(w, 'A1').clips.find((c) => c.at === 3)!;
    assert.ok(T(w, 'V1').clips.some((c) => c.at === 3) && T(w, 'V1').clips.length === 4, 'the picture split too');
    piece.muted = true;
    T(w, 'A4').clips.push({ ...piece, id: `${piece.id}-clean`, src: CLEAN, muted: undefined, label: 'S1 · take 1 · shot 2 · demucsed' });
    delete T(w, 'A4').clips[1].muted;
    T(w, 'A4').clips.sort((a, b) => a.at - b.at);
    const a = await drop(w.tracks, 'S1 shot 2 demucsed from 00:00:03:00 to 00:00:04:00');
    assert.equal(a.taken, true, JSON.stringify(a));
    const now = await working();
    assert.equal(T(now, 'A1').clips.filter((c) => c.muted).length, 2);
    assert.equal(T(now, 'A1').clips.filter((c) => !c.muted && c.src === TAKE).length, 2, 'the pieces around it play as before');
  });

  const refused = async (tracks: TimelineTrack[], re: RegExp, what: string) => {
    const a = await drop(tracks, what);
    assert.equal(a.taken, false, `${what}: ${JSON.stringify(a)}`);
    const words = [a.why, ...('problems' in a ? a.problems ?? [] : [])].join(' | ');
    assert.match(words, re, words);
  };
  await ok('refused in words: cleanedFrom naming no track, a cleaned clip with nothing under it, over part of a clip, over one that still plays, of the same file, a cleaned track not under its own', async () => {
    const base = wholeClean(plain());
    await refused(base.tracks.map((t) => (t.id === 'A4' ? { ...t, cleanedFrom: 'A9' } : t)), /cleanedFrom names A9, and the cut has no track A9/, 'no track');
    await refused(base.tracks.map((t) => (t.id === 'A4' ? { ...t, clips: [{ ...t.clips[0], id: 'x1', at: 7, in: 0, out: 1 }] } : t)), /nothing on A1 Dialogue under it to clean/, 'nothing under');
    await refused(base.tracks.map((t) => (t.id === 'A4' ? { ...t, clips: [{ ...t.clips[0], id: 'x2', at: 2.5, in: 2.5, out: 3.5 }] } : t)), /covers only part of A1 clip c2a; split c2a/, 'part');
    await refused(base.tracks.map((t) => (t.id === 'A1' ? { ...t, clips: t.clips.map((c) => ({ ...c, muted: undefined })) } : t)), /still plays; mute it/, 'unmuted');
    await refused(base.tracks.map((t) => (t.id === 'A4' ? { ...t, clips: [{ ...t.clips[0], src: TAKE }] } : t)), /plays the same file as A1 clip c1a/, 'same file');
    const moved = [...base.tracks.filter((t) => t.id !== 'A4'), base.tracks.find((t) => t.id === 'A4')!];
    await refused(moved, /sits right under the track it was cleaned from \(A1 Dialogue\)/, 'not under');
    await refused(base.tracks.map((t) => (t.id === 'A4' ? { ...t, cleanedFrom: 'V1' } : t)), /cleanedFrom names V1, a video track/, 'picture');
  });
  await ok('a page step is not held to the drop\'s checks (only the shape): a cleaned clip left alone by an edit does not block the user', async () => {
    const tl = wholeClean(plain());
    T(tl, 'A1').clips[0].muted = undefined;
    const film2 = Tl.filmTargetOf('x', '/tmp/hh-cleaned-x', '/tmp/hh-cleaned-x');
    assert.deepEqual((await Tl.validateTimeline(tl, film2, { files: false })).problems, []);
    assert.ok((await Tl.validateTimeline(tl, film2, { files: false, drop: true })).problems.some((p) => /still plays/.test(p)));
  });

  // ---- the mix: the 480p (its graph is the master's and the stems' for sound), measured
  const R = await import('../src/server/edit/render');
  const rms = (x: Float32Array, a: number, b: number) => { let s = 0; const i0 = Math.round(a * SR), i1 = Math.round(b * SR); for (let i = i0; i < i1; i++) s += x[i] * x[i]; return 10 * Math.log10(s / (i1 - i0) + 1e-20); };
  const pcm = (file: string, map: string) => { const buf = execFileSync(FFMPEG, ['-hide_banner', '-v', 'error', '-i', file, '-map', map, '-af', 'aresample=async=1:first_pts=0', '-ac', '1', '-ar', String(SR), '-f', 'f32le', '-'], { maxBuffer: 1 << 28 }); return new Float32Array(buf.buffer, buf.byteOffset, buf.length / 4); };
  const cut = await working();
  await ok('the 480p plays the cleaned clip where the original is muted and the original elsewhere, never both (20 dB apart, measured)', async () => {
    const s = path.join(root, 'scratch', 'p'); mkdirSync(s, { recursive: true });
    const out = path.join(s, 'out.mp4');
    const g = await R.buildGraph(film, cut, 'proxy', out, s);
    execFileSync(FFMPEG, ['-nostdin', ...g.args.filter((a) => a !== '-progress' && a !== 'pipe:1')]);
    const x = pcm(out, '0:a');
    const full = rms(x, 2.2, 2.8), clean1 = rms(x, 0.2, 1.8), clean2 = rms(x, 3.2, 3.8), after = rms(x, 4.2, 5.8);
    assert.ok(Math.abs(full - after) < 1, `${full} ${after}`);
    for (const c of [clean1, clean2]) assert.ok(Math.abs(full - c - 20) < 1.5, `cleaned ${c} against ${full}`);
  });
  await ok('the stems: "dialogue only" is the same dialogue in use (cleaned there, original elsewhere); "everything but dialogue" has none of it', async () => {
    const s = path.join(root, 'scratch', 's'); mkdirSync(s, { recursive: true });
    const out = path.join(s, 'out.mp4');
    const dlg = RO.dialogueTracks(cut);
    assert.deepEqual([...dlg].sort(), ['A1', 'A4']);
    const g = await R.buildGraph(film, cut, 'proxy', out, s, { bed: true, stems: { dialogue: dlg } });
    const extra = g.stems.flatMap((st) => ['-map', `[${st.label}]`, '-c:a', 'pcm_s16le', path.join(s, `${st.name}.wav`)]);
    execFileSync(FFMPEG, ['-nostdin', ...g.args.filter((a) => a !== '-progress' && a !== 'pipe:1'), ...extra]);
    const d = pcm(path.join(s, 'dialogue.wav'), '0:a'), r = pcm(path.join(s, 'no-dialogue.wav'), '0:a');
    assert.ok(Math.abs(rms(d, 2.2, 2.8) - rms(d, 0.2, 1.8) - 20) < 1.5, 'cleaned 20 dB under the original');
    assert.ok(rms(r, 0.2, 5.8) < -80, `no dialogue in the rest: ${rms(r, 0.2, 5.8)}`);
    assert.ok(g.stems.some((st) => st.name === 'dialogue' && /A1, A4/.test(st.what)));
  });
  await ok('the master\'s graph leaves the muted original out and lays the cleaned clip (the same sound code as the 480p)', async () => {
    const s = path.join(root, 'scratch', 'm'); mkdirSync(s, { recursive: true });
    const g = await R.buildGraph(film, cut, 'master', path.join(s, 'out.mp4'), s);
    const ins = g.inputArgs.join(' ');
    assert.ok(ins.includes('take-demucs.wav'));
    // the two muted originals are not read: four streams (two pieces of the take, two of the cleaned file); the one at 0
    // (the cleaned clip, on A4) goes first into amix, or the sound before the first A1 clip would be lost
    assert.match(g.summary.join('\n'), /sound: 4 clips from A1, A4/);
    const script = readFileSync(g.script, 'utf8');
    const first = /^(\[a\d+\])\[/m.exec(script.split('\n').find((l) => l.includes('amix=')) ?? '')?.[1];
    const firstLine = script.split('\n').find((l) => first && l.endsWith(`${first};`)) ?? '';
    assert.ok(/atrim=start=0:end=2/.test(firstLine) && !/adelay/.test(firstLine), firstLine);
  });
  await ok('"Hear it in the film" lays the cleaned clip, not the muted original', () => {
    const { pieces } = H.piecesFor(cut.tracks, { id: 'm', label: 'm', at: 100, ends: 101, places: {} }, undefined, { start: 0, end: 2 });
    assert.deepEqual(pieces.map((p) => p.src.split('/').pop()), ['take-demucs.wav']);
  });

  // ---- the page's model: the pair stays together (an edit, then keepCleaned, as the Edit page's apply does)
  const tl0 = wholeClean(plain());
  const pageEdit = (e: { tl: Timeline; note: string } | undefined, before = tl0) => { assert.ok(e, 'an edit'); return Cl.keepCleaned(before, e.tl); };
  const pair = (tl: Timeline) => { const o = C(tl, 'A1', 'c1a')!, c = C(tl, 'A4', 'c1a-clean')!; return { o, c }; };
  const same = (tl: Timeline) => { const { o, c } = pair(tl); assert.ok(c && o.at === c.at && o.in === c.in && o.out === c.out && o.speed === c.speed, JSON.stringify({ o, c })); };
  await ok('moving the shot moves its cleaned clip; grabbing the cleaned clip moves the shot', () => {
    // shot 2 cleaned, moved 1 s later (nothing after it)
    const t2 = JSON.parse(JSON.stringify(plain())) as Timeline;
    C(t2, 'A1', 'c2a')!.muted = true;
    t2.tracks.splice(2, 0, cleanTrack([{ ...C(t2, 'A1', 'c2a')!, id: 'c2a-clean', src: CLEAN }]));
    delete C(t2, 'A4', 'c2a-clean')!.muted;
    const p2 = (tl: Timeline) => ({ o: C(tl, 'A1', 'c2a')!, c: C(tl, 'A4', 'c2a-clean')! });
    const a = Cl.keepCleaned(t2, M.moveClip(t2, { trackId: 'V1', clipId: 'c2' }, 24, false)!.tl).tl;
    assert.ok(p2(a).o.at === 3 && p2(a).c.at === 3 && p2(a).c.in === 2, JSON.stringify(p2(a)));
    const b = M.moveClip(t2, { trackId: 'A4', clipId: 'c2a-clean' }, 24, false)!.tl;
    assert.equal(C(b, 'V1', 'c2')!.at, 3, 'the picture moved');
    assert.equal(Cl.keepCleaned(t2, b).tl.tracks.find((t) => t.id === 'A4')!.clips[0].at, 3);
    const m = M.moveClips(t2, [{ trackId: 'V1', clipId: 'c2' }], 12)!.tl;
    assert.equal(Cl.keepCleaned(t2, m).tl.tracks.find((t) => t.id === 'A4')!.clips[0].at, 2.5, 'a group move too');
  });
  await ok('trimming the shot (head with ripple, tail without) trims the cleaned clip the same; what follows on A4 moves with the film', () => {
    const two = wholeClean(plain());
    // a second cleaned clip, over shot 2, to see the ripple carry it
    C(two, 'A1', 'c2a')!.muted = true;
    T(two, 'A4').clips.push({ ...C(two, 'A1', 'c2a')!, id: 'c2a-clean', src: CLEAN, muted: undefined });
    delete C(two, 'A4', 'c2a-clean')!.muted;
    const a = Cl.keepCleaned(two, M.trimClip(two, { trackId: 'V1', clipId: 'c1' }, 'head', 12, true)!.tl).tl;
    same(a);
    assert.equal(pair(a).c.in, 0.5);
    assert.equal(C(a, 'A4', 'c2a-clean')!.at, C(a, 'A1', 'c2a')!.at);
    assert.equal(C(a, 'A1', 'c2a')!.at, 1.5);
    const b = pageEdit(M.trimClip(tl0, { trackId: 'A1', clipId: 'c1a' }, 'tail', -6, false)).tl;
    same(b); assert.equal(pair(b).c.out, 1.75);
  });
  await ok('splitting the shot splits its cleaned clip at the same frame; both pieces stay paired', () => {
    const a = pageEdit(M.splitClip(tl0, { trackId: 'V1', clipId: 'c1' }, 24)).tl;
    assert.equal(T(a, 'A4').clips.length, 2);
    assert.equal(Cl.cleanedPairs(a).length, 2);
    const b = M.splitClip(tl0, { trackId: 'A4', clipId: 'c1a-clean' }, 24)!.tl;
    assert.equal(T(b, 'V1').clips.length, 3, 'a split on the cleaned clip splits the shot');
  });
  await ok('a join moved, a speed change: the cleaned clip follows', () => {
    const a = pageEdit(M.rollEdit(tl0, { trackId: 'A1', clipId: 'c1a' }, { trackId: 'A1', clipId: 'c2a' }, -6, () => 6)).tl;
    same(a); assert.equal(pair(a).c.out, 1.75);
    const b = pageEdit(M.retimeClips(tl0, [{ trackId: 'V1', clipId: 'c1' }], 0.5)).tl;
    same(b); assert.equal(pair(b).c.speed, 0.5);
    const c = M.retimeClips(tl0, [{ trackId: 'A4', clipId: 'c1a-clean' }, { trackId: 'A1', clipId: 'c1a' }], 2)!.tl;
    assert.equal(C(c, 'V1', 'c1')!.speed, 2, 'the cleaned clip and its original asked together: retimed once');
  });
  await ok('deleting the shot (ripple) takes its cleaned clip with it; deleting only the cleaned clip unmutes the original and keeps the shot', () => {
    const d = M.deleteClip(tl0, { trackId: 'V1', clipId: 'c1' }, true)!;
    const a = pageEdit(d);
    assert.equal(T(a.tl, 'A4').clips.length, 0);
    assert.equal(C(a.tl, 'A1', 'c2a')!.at, 0);
    assert.match(d.note, /deleted S1 · take 1 · shot 1 and its cleaned dialogue, what follows moved back/);
    // a delete by another way (a layout or the boards put back, which take the scene's dialogue out): keepCleaned takes it
    const gone = JSON.parse(JSON.stringify(tl0)) as Timeline;
    T(gone, 'A1').clips = T(gone, 'A1').clips.filter((c) => c.id !== 'c1a');
    const k = Cl.keepCleaned(tl0, gone);
    assert.equal(T(k.tl, 'A4').clips.length, 0);
    assert.match(k.said.join(), /its cleaned dialogue went with it/);
    const b = M.deleteClip(tl0, { trackId: 'A4', clipId: 'c1a-clean' }, true)!;
    assert.equal(C(b.tl, 'A1', 'c1a')!.muted, undefined);
    assert.equal(C(b.tl, 'V1', 'c1')!.at, 0);
    assert.match(b.note, /took the cleaned dialogue off S1 · take 1 · shot 1 \(A4 Dialogue demucsed\): the original plays there again/);
  });
  await ok('deleting the cleaned track unmutes every original under it; a move of tracks never puts one between A1 and A4', () => {
    const a = M.deleteTrack(tl0, 'A4')!;
    assert.equal(C(a.tl, 'A1', 'c1a')!.muted, undefined);
    assert.match(a.note, /the original dialogue under it plays again \(1 clip\)/);
    assert.match(M.whyNotMoveTrack(tl0, 'A4', 1) ?? '', /A4 stays under A1/);
    assert.match(M.whyNotMoveTrack(tl0, 'A2', -1) ?? '', /A4 stays under A1/);
  });
  await ok('the clip mute: one step each way on any sound clip, undone by the step before; the menu\'s one-press swap plays the other of a pair', () => {
    const e = M.patchClip(tl0, { trackId: 'A1', clipId: 'c2a' }, { muted: true }, 'muted S1 · take 1 · shot 2')!;
    assert.equal(C(e.tl, 'A1', 'c2a')!.muted, true);
    assert.equal(C(tl0, 'A1', 'c2a')!.muted, undefined, 'the cut before is untouched (undo goes back to it)');
    assert.equal(Cl.pairPlaying(tl0, { trackId: 'A1', clipId: 'c1a' }), 'cleaned');
    const s = Cl.playHere(tl0, { trackId: 'A4', clipId: 'c1a-clean' }, 'original')!;
    assert.equal(Cl.pairPlaying(s.tl, { trackId: 'A1', clipId: 'c1a' }), 'original');
    assert.match(s.note, /the original dialogue plays here, its cleaned version \(A4\) muted/);
    assert.equal(Cl.playHere(tl0, { trackId: 'A4', clipId: 'c1a-clean' }, 'cleaned'), undefined, 'already plays');
  });

  // ---- another take after the clean
  await ok('"Replace with another take" on the shot: the cleaned clip comes off, the new sound plays unmuted, marked "take changed"', () => {
    const e = M.replaceTake(tl0, { trackId: 'V1', clipId: 'c1' }, TAKE2, { scene: 'S1', take: 'take 2' }, 'S1 · take 2', 6)!;
    assert.equal(T(e.tl, 'A4').clips.length, 0);
    assert.equal(C(e.tl, 'A1', 'c1a')!.src, TAKE2);
    assert.equal(C(e.tl, 'A1', 'c1a')!.muted, undefined);
    assert.equal(C(e.tl, 'A1', 'c1a')!.notCleaned, 'take changed');
    assert.match(e.note, /its cleaned dialogue taken off: take changed/);
    assert.deepEqual(Cl.notCleanedMarks(e.tl).map((m) => [m.trackId, m.from, m.to, m.why]), [['A4', 0, 48, 'take changed']]);
    // Alma cleans the new take there later: the mark goes as soon as a cleaned clip lies over it
    const later = JSON.parse(JSON.stringify(e.tl)) as Timeline;
    T(later, 'A4').clips.push({ ...C(later, 'A1', 'c1a')!, id: 'n1', src: CLEAN, notCleaned: undefined });
    assert.equal(Cl.notCleanedMarks(later).length, 0);
  });
  await ok('the Takes view\'s "Use in the film" (and the New takes page) the same, as one step', () => {
    const by = new Map([[TAKE, { src: TAKE, scene: 'S1', name: 'take 1', seconds: 6, cuts: [2], state: 'ready' as const }], [TAKE2, { src: TAKE2, scene: 'S1', name: 'take 2', seconds: 6, cuts: [2], state: 'ready' as const }]]);
    const e = Sh.withPicks(tl0, [{ scene: 'S1', n: 1, src: TAKE2 }], by, new Map())!;
    assert.ok(e, 'a step');
    assert.equal(T(e.tl, 'A4').clips.length, 0);
    const snd = T(e.tl, 'A1').clips.find((c) => c.src === TAKE2)!;
    assert.ok(snd && !snd.muted && snd.notCleaned === 'take changed', JSON.stringify(snd));
    assert.match(e.note, /its cleaned dialogue taken off: take changed/);
  });

  // ---- the dialogue in use
  await ok('the dialogue tracks are A1, its "Dialogue 2" and their cleaned tracks; a cleaned track is never counted as effects', () => {
    const tl = wholeClean(plain());
    tl.tracks.push({ id: 'A5', kind: 'audio', name: 'Dialogue 2', clips: [] }, { id: 'A6', kind: 'audio', name: 'Dialogue 2 clean', cleanedFrom: 'A5', clips: [] }, { id: 'A7', kind: 'audio', name: 'Music', clips: [shot('m', CLEAN, 0, 1, 0)] });
    assert.deepEqual([...Cl.dialogueTrackIds(tl)].sort(), ['A1', 'A4', 'A5', 'A6']);
    assert.deepEqual(L.soundCounts(tl), { music: 1, effects: 0, first: { trackId: 'A7', clipId: 'm', at: 0 } });
  });
  await ok('"Create subtitles" lists the dialogue in use: the cleaned clip where it plays, not the muted original under it', () => {
    // dialogueList (Subtitles.tsx) reads the dialogue tracks' clips that are not muted
    const ids = Cl.dialogueTrackIds(cut);
    const heard = cut.tracks.filter((t) => ids.has(t.id) && !t.muted).flatMap((t) => t.clips.filter((c) => !c.muted).map((c) => `${t.id}:${c.at}`)).sort();
    assert.deepEqual(heard, ['A1:2', 'A1:4', 'A4:0', 'A4:3']);
    const src = readFileSync(path.join(__dirname, '..', 'src', 'components', 'edit', 'Subtitles.tsx'), 'utf8');
    assert.match(src, /const ids = dialogueTrackIds\(tl\);[\s\S]*t\.clips\.filter\(\(c\) => !c\.muted\)/);
  });

  // ---- old cuts
  await ok('an old-style cut (its Dialogue clips repointed at the cleaned file, no cleanedFrom) is left exactly as it is', async () => {
    const old = plain();
    for (const c of T(old, 'A1').clips) c.src = CLEAN;
    const e = M.moveClip(old, { trackId: 'V1', clipId: 'c1' }, 12, false)!;
    const k = Cl.keepCleaned(old, e.tl);
    assert.equal(k.tl, e.tl, 'the same object: nothing to do');
    assert.deepEqual(k.said, []);
    assert.equal(Cl.cleanedPairs(old).length, 0);
    assert.equal(Cl.notCleanedMarks(old).length, 0);
    assert.deepEqual([...RO.dialogueTracks(old)], ['A1']);
    const film2 = Tl.filmTargetOf('x', '/tmp/hh-cleaned-x', '/tmp/hh-cleaned-x');
    assert.deepEqual((await Tl.validateTimeline(old, film2, { files: false, drop: true })).problems, []);
    const r = M.replaceTake(old, { trackId: 'V1', clipId: 'c1' }, TAKE2, { scene: 'S1', take: 'take 2' }, 'S1 · take 2', 6)!;
    assert.equal(C(r.tl, 'A1', 'c1a')!.notCleaned, undefined, 'no mark on a cut that has no cleaned track');
  });
  await ok('the sample film\'s cut checks out as a drop would, with its three cleans paired (two of take 1, one of take 2)', async () => {
    const { cleanedCut } = await import('../src/fixtures/cleaned');
    const s = cleanedCut();
    const film2 = Tl.filmTargetOf('x', '/tmp/hh-cleaned-x', '/tmp/hh-cleaned-x');
    assert.deepEqual((await Tl.validateTimeline(s, film2, { files: false, drop: true })).problems, []);
    assert.deepEqual(Cl.cleanedPairs(s).map((p) => p.original.clipId), ['s4-2a', 's4-5-p2a', 's4-6a']);
  });

  // ---- the options of a cleaned clip
  const opt = (src: string, name: string, seconds?: number) => ({ src, files: [src], name, seconds });
  await ok('the sample: a cleaned clip of take 1 lists take 1\'s cleanings only, one of take 2 lists take 2\'s; the other take\'s refused in one sentence', async () => {
    const Fx = await import('../src/fixtures/cleaned');
    const s = Fx.cleanedCut();
    const g = Fx.cleanedSampleOptions(Fx.CLEANED_FILM, [Fx.CLEANED_FILE.replace(/\/[^/]+$/, '')])![0].options;
    assert.equal(g.length, 3);
    const one = Cl.cleanedOptionFit(s, { trackId: 'A4', clipId: 's4-2a-clean' }, g)!;
    assert.deepEqual(one.fit.map((o) => o.src), [Fx.CLEANED_FILE, Fx.CLEANED_FILE_V2]);
    assert.equal(one.why.get(Fx.CLEANED_FILE_TAKE2), 'S4 take 2 demucs is a cleaning of S4 take 2, not of S4 take 1, so it cannot go in this clip\'s place.');
    const two = Cl.cleanedOptionFit(s, { trackId: 'A4', clipId: 's4-6a-clean' }, g)!;
    assert.deepEqual(two.fit.map((o) => o.src), [Fx.CLEANED_FILE_TAKE2]);
    assert.equal(two.why.get(Fx.CLEANED_FILE_V2), 'S4 take 1 demucs v 2 is a cleaning of S4 take 1, not of S4 take 2, so it cannot go in this clip\'s place.');
    assert.equal(Cl.cleanedOptionFit(s, { trackId: 'A2', clipId: 'boom' }, g), undefined, 'any other clip: every option stands');
    assert.equal(Cl.cleanedOptionFit(s, { trackId: 'A1', clipId: 's4-2a' }, g), undefined, 'the original under it is not a cleaned clip');
  });
  await ok('a file no cleaned clip plays goes by its name ("S1-take1-…", not "S1-take10-…"); one too short for the clip\'s stretch is refused, saying so', () => {
    const tl = wholeClean(plain());
    const r = { trackId: 'A4', clipId: 'c1a-clean' };
    const D = `${F}/audio/cleaned`;
    const g = [opt(CLEAN, 'take demucs', 6), opt(`${D}/S1-take1-demucs-v2.wav`, 'S1 take 1 demucs v 2', 6), opt(`${D}/S1-take10-demucs.wav`, 'S1 take 10 demucs', 6),
      opt(`${D}/S1-take1-short.wav`, 'S1 take 1 short', 1.5), opt(`${D}/room-tone.wav`, 'room tone', 6)];
    const f = Cl.cleanedOptionFit(tl, r, g)!;
    assert.deepEqual(f.fit.map((o) => o.name), ['take demucs', 'S1 take 1 demucs v 2'], 'the one in the film and the one named after its take');
    assert.equal(f.why.get(`${D}/S1-take10-demucs.wav`), 'S1 take 10 demucs is a cleaning of S1 take 10, not of S1 take 1, so it cannot go in this clip\'s place.');
    assert.equal(f.why.get(`${D}/S1-take1-short.wav`), 'S1 take 1 short is 1.50 s long and this clip plays S1 take 1 up to 2.00 s, so it cannot go in its place.');
    assert.equal(f.why.get(`${D}/room-tone.wav`), 'Room tone is not a cleaning of S1 take 1, so it cannot go in this clip\'s place.');
  });
  await ok('the shape of a real cut (S3 take 2 shot 8): S2\'s cleaning is not listed (it was, and Use snapped back: keepCleaned put the take\'s stretch back on the 10.1 s file); S3\'s too-short first try neither', () => {
    const G = 'assets/films/d/generations', A = 'assets/films/d/audio/cleaned';
    const s2 = { id: 'k2', src: `${G}/S2/takes/take2/S2-take2-480p.mp4`, in: 1.916667, out: 6.208333, at: 29.333333, label: 'S2 · take 2 · shot 2', takeRef: { scene: 'S2', take: 'take 2' } };
    const s3 = { id: 'k3', src: `${G}/S3/takes/take2/S3-take2-480p.mp4`, in: 19.958333, out: 22.041667, at: 56.5, label: 'S3 · take 2 · shot 8', takeRef: { scene: 'S3', take: 'take 2' } };
    const tl: Timeline = { version: 'v13', fps: 24, width: 480, height: 854, at: '', markers: [], tracks: [
      { id: 'A1', kind: 'audio', name: 'Dialogue', clips: [{ ...s2, muted: true }, { ...s3, muted: true }] },
      { id: 'A4', kind: 'audio', name: 'Dialogue demucsed', cleanedFrom: 'A1', clips: [{ ...s2, id: 'k2-clean', src: `${A}/S2-take2-demucs.wav` }, { ...s3, id: 'k3-clean', src: `${A}/S3-take2-demucs-v2.wav` }] },
    ] };
    const g = [opt(`${A}/S2-take2-demucs.wav`, 'S 2 take 2 demucs', 10.091678), opt(`${A}/S3-take2-demucs-drums-only-v3.wav`, 'S 3 take 2 demucs drums only v 3', 22.08),
      opt(`${A}/S3-take2-demucs-v2.wav`, 'S 3 take 2 demucs v 2', 22.08), opt(`${A}/S3-take2-demucs.wav`, 'S 3 take 2 demucs', 21.952018)];
    const r = { trackId: 'A4', clipId: 'k3-clean' };
    // the cause: the swap keeps the clip's place, then keepCleaned puts the take's stretch back (19.96 to 22.04 s), past the end of the 10.1 s file
    const sw = M.swapSound(tl, r, g[0])!;
    const back = C(Cl.keepCleaned(tl, sw.tl).tl, 'A4', 'k3-clean')!;
    assert.equal(back.src, g[0].src); assert.equal(back.out, 22.041667, 'out past the end of the file: the server refuses the step');
    const f = Cl.cleanedOptionFit(tl, r, g)!;
    assert.deepEqual(f.fit.map((o) => o.src), [g[1].src, g[2].src]);
    assert.equal(f.why.get(g[0].src), 'S 2 take 2 demucs is a cleaning of S2 take 2, not of S3 take 2, so it cannot go in this clip\'s place.');
    assert.equal(f.why.get(g[3].src), 'S 3 take 2 demucs is 21.95 s long and this clip plays S3 take 2 up to 22.04 s, so it cannot go in its place.');
    // a fitting one goes in and stays: keepCleaned leaves it as the swap made it
    const ok2 = M.swapSound(tl, r, g[1])!;
    assert.deepEqual(C(Cl.keepCleaned(tl, ok2.tl).tl, 'A4', 'k3-clean'), C(ok2.tl, 'A4', 'k3-clean'));
    // and the S2 clip lists only S2's
    assert.deepEqual(Cl.cleanedOptionFit(tl, { trackId: 'A4', clipId: 'k2-clean' }, g)!.fit.map((o) => o.src), [g[0].src]);
  });

  // ---- the shape of a real cut with edits: a pick-up's take over a cleaned shot, and the
  // sound that sat on "A4 Dialogue demucsed" with nothing under it, after which the cut refused every drop of Alma's
  {
    const G = 'assets/films/d/generations', A = 'assets/films/d/audio/cleaned';
    const T2 = `${G}/S3/takes/take2/S3-take2-480p.mp4`, T1 = `${G}/S3/takes/take1/S3-take1-480p.mp4`, FX = `${G}/FIX-unsure-S3/takes/take1/FIX-unsure-S3-take1-480p.mp4`;
    const s3 = { id: 'cmx0id2gwg', src: T2, in: 7.041667, out: 10.041667, at: 45.25, label: 'S3 · take 2 · shot 3', takeRef: { scene: 'S3', take: 'take 2' } };
    const s4 = { id: 'cmx0ig0ehm', src: T1, in: 9.375, out: 11.041667, at: 48.25, label: 'S3 · take 1 · shot 4', takeRef: { scene: 'S3', take: 'take 1' } };
    const s8 = { id: 'cmx0ie9mtl', src: T2, in: 19.958333, out: 22.041667, at: 59, label: 'S3 · take 2 · shot 8', takeRef: { scene: 'S3', take: 'take 2' } };
    /** v36's S3 shots 3, 4 and 8, with shot 3 cleaned as Alma's drop cleans one (and shot 8 as in v36), take 2's shot 4
     *  sound on A2 Dialogue 2, an empty V2 and an effects track. */
    const real = (): Timeline => ({ version: 'v36', fps: 24, width: 480, height: 854, at: '', markers: [], tracks: [
      { id: 'V2', kind: 'video', name: 'Inserts', clips: [] },
      { id: 'V1', kind: 'video', name: 'Picture', clips: [s3, s4, s8] },
      { id: 'A1', kind: 'audio', name: 'Dialogue', clips: [{ ...s3, id: 'cmx0id2gwga', muted: true }, { ...s4, id: 'cmx0ig0ehma' }, { ...s8, id: 'cmx0ie9mtla', muted: true }] },
      { id: 'A4', kind: 'audio', name: 'Dialogue demucsed', cleanedFrom: 'A1', clips: [{ ...s3, id: 'cmx0id2gwga-clean', src: `${A}/S3-take2-demucs.wav` }, { ...s8, id: 'cmx0ie9mtla-clean', src: `${A}/S3-take2-demucs-drums-only-v3.wav` }] },
      { id: 'A2', kind: 'audio', name: 'Dialogue 2', clips: [{ id: 'cmx0ig0ehm-t2snd', src: T2, in: 10.042, out: 11.708667, at: 48.25, unlinked: true, label: 'S3 · take 2 · shot 4 (sound)' }] },
      { id: 'A3', kind: 'audio', name: 'Effects', clips: [] },
    ] });
    const by: import('../src/components/edit/shots').BySrc = new Map([
      [T2, { src: T2, scene: 'S3', name: 'take 2', seconds: 22.08, cuts: [4.291667, 7.041667, 10.041667, 19.958333], state: 'ready' as const }],
      [T1, { src: T1, scene: 'S3', name: 'take 1', seconds: 22.2, cuts: [1, 2, 9.375, 11.041667], state: 'ready' as const }],
      [FX, { src: FX, scene: 'S3', name: 'take 1', seconds: 6.041667, cuts: [5.166667], ids: [3, 4], state: 'ready' as const }],
    ]);
    const film3 = Tl.filmTargetOf('x', '/tmp/hh-cleaned-x', '/tmp/hh-cleaned-x');
    /** The page's own step (EditPage apply): keepCleaned, then the overlapping sounds side by side. */
    const page = (before: Timeline, e: { tl: Timeline } | undefined) => { assert.ok(e, 'a step'); return M.tidyOverlaps(Cl.keepCleaned(before, e.tl).tl).tl; };
    /** The cut after a page step takes any later drop of Alma's: every cleaned clip over its muted original (the drop's
     *  own rule, the server's), checked with the step's cut as the base and without one. */
    const takesDrops = async (tl: Timeline, what: string) => {
      assert.deepEqual(Cl.cleanedDropProblems(tl), [], `${what}: the cut as a whole`);
      assert.deepEqual((await Tl.validateTimeline(tl, film3, { files: false, drop: true, base: tl })).problems, [], `${what}: an unrelated drop on it`);
    };
    const strays = (tl: Timeline) => tl.tracks.filter((t) => t.cleanedFrom).flatMap((t) => t.clips.filter((c) => !Cl.twinOf(tl, { trackId: t.id, clipId: c.id })).map((c) => `${t.id}:${c.id}`));
    const swapped = (tl: Timeline, what: string) => {
      assert.ok(!T(tl, 'A4').clips.some((c) => c.at < 50 && c.at + c.out - c.in > 45.25), `${what}: the cleaned clip of the old take is off`);
      assert.ok(T(tl, 'A4').clips.some((c) => c.id === 'cmx0ie9mtla-clean'), `${what}: shot 8's clean stays`);
      const snd = T(tl, 'A1').clips.find((c) => c.src === FX)!;
      assert.ok(snd && !snd.muted && snd.notCleaned === 'take changed', `${what}: the new sound on A1, playing, marked: ${JSON.stringify(snd)}`);
      const pic = T(tl, 'V1').clips.find((c) => c.src === FX)!;
      assert.ok(pic.at === snd.at && pic.out - pic.in === snd.out - snd.in, `${what}: the sound as long as its picture, under it`);
      assert.ok(!T(tl, 'A1').clips.some((c) => c.src === T2 && c.at === 45.25), `${what}: the old take's sound gone`);
      assert.deepEqual(strays(tl), [], what);
    };
    await ok('the pick-up\'s take put in place of a cleaned shot (Takes view click and bring back = putShot, the Takes view\'s and the New takes page\'s Use = withPicks): cleaned clip off, its own sound on A1 unmuted and marked, the cut takes a later drop', async () => {
      const tl0 = real();
      await takesDrops(tl0, 'the fixture');
      const put = page(tl0, Sh.putShot(tl0, 'S3', 3, by.get(FX)!, 'FIX-unsure-S3 · take 1', by));
      swapped(put, 'putShot');
      await takesDrops(put, 'putShot');
      const use = page(tl0, Sh.withPicks(tl0, [{ scene: 'S3', n: 3, src: FX }], by, new Map()));
      swapped(use, 'withPicks');
      await takesDrops(use, 'withPicks');
    });
    await ok('"Replace with another take…" (clip menu and Inspector) on the cleaned shot: the same, the cut takes a later drop', async () => {
      const tl0 = real();
      const e = page(tl0, M.replaceTake(tl0, { trackId: 'V1', clipId: 'cmx0id2gwg' }, FX, { scene: 'S3', take: 'FIX-unsure-S3 · take 1' }, 'S3 · FIX-unsure-S3 · take 1', 6.041667));
      assert.equal(C(e, 'A1', 'cmx0id2gwga')!.src, FX);
      assert.ok(!C(e, 'A1', 'cmx0id2gwga')!.muted && C(e, 'A1', 'cmx0id2gwga')!.notCleaned === 'take changed');
      assert.equal(C(e, 'A4', 'cmx0id2gwga-clean'), undefined);
      assert.deepEqual(strays(e), []);
      await takesDrops(e, 'replaceTake');
    });
    await ok('what put the sound on A4 (the user unlinked it and dragged it a row down, as S1 shot 3 in v35): the page refuses a cleaned track as a move, a group move, a paste or a dropped file\'s or take\'s sound', async () => {
      const tl0 = real();
      const put = page(tl0, Sh.putShot(tl0, 'S3', 3, by.get(FX)!, 'FIX-unsure-S3 · take 1', by));
      const pic = T(put, 'V1').clips.find((c) => c.src === FX)!, snd = T(put, 'A1').clips.find((c) => c.src === FX)!;
      const un = page(put, M.setLinked(put, { trackId: 'V1', clipId: pic.id }, false));
      const r = { trackId: 'A1', clipId: snd.id };
      assert.equal(M.canMoveToTrack(un, r, 'A4'), false);
      assert.equal(M.whyNotMoveToTrack(un, r, 'A4'), 'cleaned versions only');
      assert.equal(M.moveToTrack(un, r, 'A4'), undefined);
      assert.match(M.planTrackMove(un, [r], r, 'A4').why ?? '', /A4 Dialogue demucsed holds only the cleaned versions of A1 Dialogue's clips/);
      // Dialogue 2 still takes it, as before
      assert.ok(M.moveToTrack(un, r, 'A2'));
      // a paste onto A4 is refused; a cleaned clip copied and pasted goes on the track it was cleaned from
      assert.match(M.pasteClip(un, snd, 'A4', 2000).error ?? '', /holds only the cleaned versions/);
      const cc = C(un, 'A4', 'cmx0ie9mtla-clean')!;
      const pc = M.pasteClips(un, [{ clip: cc, kind: 'audio', trackId: 'A4' }], 24 * 70).edit!;
      assert.deepEqual(pc.refs.map((x) => x.trackId), ['A1']);
      // a take dragged onto V2 over shot 4 (A4 is free there): its sound goes on an effects track, never on A4
      const P = await import('../src/components/edit/dragTake');
      const d = P.placeTake(tl0, { t: by.get(FX)!, n: 3 }, 'take 1', 'V2', 24 * 48.25 + 2).edit!;
      assert.deepEqual(strays(d.tl), []);
      assert.ok(d.tl.tracks.find((t) => t.clips.some((c) => c.id === `${d.ref.clipId}a`))!.id !== 'A4');
      const PF = await import('../src/components/edit/placeFile');
      assert.equal(PF.trackForFile(tl0, 'audio', ['A4'], 1158, 1190)!.id, 'A3');
    });
    await ok('the sound run past its shorter picture over the next shot goes beside the dialogue (Dialogue 3, as Alma laid it in v37), and the cut takes a later drop', async () => {
      const tl0 = real();
      const put = page(tl0, Sh.putShot(tl0, 'S3', 3, by.get(FX)!, 'FIX-unsure-S3 · take 1', by));
      const pic = T(put, 'V1').clips.find((c) => c.src === FX)!;
      const un = page(put, M.setLinked(put, { trackId: 'V1', clipId: pic.id }, false));
      const long = JSON.parse(JSON.stringify(un)) as Timeline;
      const snd = T(long, 'A1').clips.find((c) => c.src === FX)!;
      snd.out = 6.041667;
      const tidy = M.tidyOverlaps(long);
      const went = tidy.tl.tracks.find((t) => t.clips.some((c) => c.id === snd.id))!;
      assert.equal(went.name, 'Dialogue 3');
      assert.deepEqual(tidy.moved, ['Dialogue 3']);
      await takesDrops(tidy.tl, 'overhang');
    });
    await ok('an original carried to another sound track and back takes its cleaned clip along (never left over nothing); a cleaned clip taken off by a swap that left the old sound unmutes it', async () => {
      const tl0 = real();
      const r = { trackId: 'A1', clipId: 'cmx0id2gwga' };
      const a2 = page(tl0, M.moveToTrack(tl0, r, 'A2'));
      assert.deepEqual(strays(a2), []);
      assert.ok(a2.tracks.find((t) => t.cleanedFrom === 'A2')!.clips.some((c) => c.id === 'cmx0id2gwga-clean'));
      const back = page(a2, M.moveToTrack(a2, { trackId: 'A2', clipId: 'cmx0id2gwga' }, 'A1'));
      assert.deepEqual(strays(back), []);
      assert.ok(C(back, 'A4', 'cmx0id2gwga-clean'));
      await takesDrops(back, 'back on A1');
      const fx = page(tl0, M.moveToTrack(tl0, r, 'A3'));
      assert.deepEqual(strays(fx), []);
      await takesDrops(fx, 'onto Effects');
      // the old take's sound slid a few frames from its picture (unlinked): putShot leaves it; its clean comes off and it plays
      const slid = real();
      const o = C(slid, 'A1', 'cmx0id2gwga')!, k = C(slid, 'A4', 'cmx0id2gwga-clean')!;
      o.in = k.in = 6.875; o.out = k.out = 9.875; o.unlinked = true;
      const put = page(slid, Sh.putShot(slid, 'S3', 3, by.get(FX)!, 'FIX-unsure-S3 · take 1', by));
      const left = put.tracks.flatMap((t) => t.clips).find((c) => c.id === 'cmx0id2gwga')!;
      assert.ok(left && !left.muted, JSON.stringify(left));
      assert.deepEqual(strays(put), []);
      await takesDrops(put, 'slid');
    });
  }
}

main().then(() => { console.log(`\n${n} checks passed`); }, (e) => { console.error(e); process.exitCode = 1; })
  .finally(() => { if (existsSync(root)) rmSync(root, { recursive: true, force: true }); });
