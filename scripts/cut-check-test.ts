// npm run cut-check:test
// The cut check (src/server/edit/cut-check.ts, cut-check-files.ts, the drop's answer in alma-drop.ts,
// scripts/cut-check.ts). On small synthetic cuts, and one synthetic film in a temp folder (deleted after; never a
// real film): a chopped word is found at a clip's end and at its head; the same word carried on by another clip of
// the same take is not; a split edit (a shot's sound running on under the next picture) is not; a muted clip or track
// is ignored; a clip at another speed is mapped right; a cleaned copy over its muted original reads the original's
// words; the same frames played twice, a gap where the shot runs on and a gap to check, a title card not about 2 s;
// the music's level under the lines and the dip helper; --fix-words --dry prints and writes nothing, --fix-words
// writes one drop that the harness takes and after which the check is clean, with a tail put beside when the next
// clip is in the way; a drop's answer carries only the chopped words it made; a check that throws, or a slow one,
// leaves the drop taken as before. One line per check.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import type { Timeline, TimelineClip, TimelineTrack } from '../src/server/types';

const FFMPEG = '/opt/homebrew/bin/ffmpeg';
const root = mkdtempSync(path.join(os.tmpdir(), 'cut-check-test-'));
const repo = path.join(root, 'repo');
const slug = 'synth';
const dir = path.join(repo, 'assets', 'films', slug);
process.env.HARNESS_FILM_REPO = repo;
process.env.HARNESS_DIR = path.join(root, 'harness');
process.env.HARNESS_NO_CUT_WATCH = '1';
delete process.env.HARNESS_AUTO_480P;

let n = 0;
const ok = async (what: string, f: () => void | Promise<void>) => { await f(); n++; console.log(`ok · ${what}`); };

const T1 = 'generations/S1/takes/take1', T2 = 'generations/S2/takes/take1';
const F = `assets/films/${slug}`;
const SRC1 = `${F}/${T1}/S1-take1-480p.mp4`, SRC2 = `${F}/${T2}/S2-take1-480p.mp4`;
// the word times of the two takes (seconds of the file)
const W1 = [{ text: 'Hello', start: 0.5, end: 1.0 }, { text: 'there.', start: 1.1, end: 1.9 }, { text: 'Friend', start: 3.0, end: 3.6 }, { text: 'goodbye.', start: 4.2, end: 5.0 }];
const W2 = [{ text: 'Who', start: 0.4, end: 0.7 }, { text: 'knows?', start: 0.8, end: 1.5 }];
const words: Record<string, { text: string; start: number; end: number }[]> = { [T1]: W1, [T2]: W2 };
const wordsOf = (d: string) => words[d];

const clip = (id: string, src: string, inn: number, out: number, at: number, extra: Partial<TimelineClip> = {}): TimelineClip =>
  ({ id, src, in: inn, out, at, label: `${src.includes('S2') ? 'S2' : 'S1'} · take 1 · ${id}`, takeRef: { scene: src.includes('S2') ? 'S2' : 'S1', take: 'take 1' }, ...extra });
const cutOf = (v: TimelineClip[], a: TimelineClip[], more: TimelineTrack[] = []) => ({
  fps: 24 as const, tracks: [
    { id: 'V1', kind: 'video' as const, name: 'Picture', clips: v },
    { id: 'A1', kind: 'audio' as const, name: 'Dialogue', clips: a },
    ...more,
  ],
});
const twin = (c: TimelineClip, extra: Partial<TimelineClip> = {}): TimelineClip => ({ ...c, id: `${c.id}a`, ...extra });

async function main() {
  const C = await import('../src/server/edit/cut-check');
  const M = await import('../src/components/edit/model');
  const word = (r: ReturnType<typeof C.checkCut>) => r.faults.filter((f) => f.kind === 'word-end' || f.kind === 'word-start');

  await ok('a word chopped at a clip\'s end is found, with film time, clip and the fix in frames', () => {
    const v = clip('c1', SRC1, 0, 1.5, 0); // ends inside "there." (1.1–1.9)
    const r = C.checkCut(cutOf([v], [twin(v)]), wordsOf);
    const w = word(r);
    assert.equal(w.length, 1, JSON.stringify(r.faults));
    assert.equal(w[0].kind, 'word-end');
    assert.equal(w[0].clip, 'c1a');
    assert.equal(w[0].tc, '00:00:01:12');
    assert.equal(w[0].word!.text, 'there.');
    assert.equal(w[0].fix!.frames, 10 + 5);   // 0.4 s = 9.6 f of the word cut off → 10, plus 5
    assert.match(w[0].words, /carry this clip's sound 15 frames further \(to the word's end plus 5 frames\) with a 5-frame fade/);
  });

  await ok('a word chopped at a clip\'s head is found', () => {
    const v = clip('c1', SRC1, 1.4, 3, 0);
    const w = word(C.checkCut(cutOf([v], [twin(v)]), wordsOf));
    assert.deepEqual(w.map((f) => `${f.kind}:${f.word!.text}`), ['word-start:there.']);
  });

  await ok('the clip ending right at the word times\' end still chops it (they end early); half a frame past is clear', () => {
    const at = (out: number) => { const v = clip('c1', SRC1, 0, out, 0); return word(C.checkCut(cutOf([v], [twin(v)]), wordsOf)).length; };
    assert.equal(at(1.9), 1);
    assert.equal(at(1.9 + 0.4 / 24), 1);
    assert.equal(at(1.9 + 1 / 24), 0);
    assert.equal(at(2.5), 0);
  });

  await ok('the same word carried on by another clip of the same take, in sync, is not flagged', () => {
    const v = clip('c1', SRC1, 0, 1.5, 0);
    const tail = clip('c1t', SRC1, 1.5, 2.2, 1.5, { unlinked: true });
    const r = C.checkCut(cutOf([v], [twin(v)], [{ id: 'A2', kind: 'audio', name: 'Dialogue 2', clips: [tail] }]), wordsOf);
    assert.equal(word(r).length, 0, JSON.stringify(r.faults));
    // the same stretch out of sync carries nothing
    const r2 = C.checkCut(cutOf([v], [twin(v)], [{ id: 'A2', kind: 'audio', name: 'Dialogue 2', clips: [{ ...tail, at: 3 }] }]), wordsOf);
    assert.equal(word(r2).filter((f) => f.clip === 'c1a').length, 1);
  });

  await ok('a split edit (a shot\'s sound running on under the next picture, on Dialogue 2) is not flagged, nor the next shot', () => {
    const a = clip('c1', SRC1, 0, 1.5, 0, { unlinked: true });            // the picture cuts inside "there."
    const b = clip('c2', SRC2, 0, 2, 1.5);
    const aSound = { ...a, id: 'c1a', out: 2.4 };                         // its sound runs on 0.9 s under c2
    const r = C.checkCut(cutOf([a, b], [twin(b)], [{ id: 'A2', kind: 'audio', name: 'Dialogue 2', clips: [aSound] }]), wordsOf);
    assert.equal(r.faults.length, 0, JSON.stringify(r.faults));
    // a J cut: c2's sound starts 0.5 s before its picture, under c1
    const j = C.checkCut(cutOf([a, b], [twin(a, { out: 2.4 })], [{ id: 'A2', kind: 'audio', name: 'Dialogue 2', clips: [{ ...b, id: 'c2a', in: 0, at: 1.5 }] }]), wordsOf);
    assert.equal(j.faults.length, 0, JSON.stringify(j.faults));
  });

  await ok('a muted clip, a muted track and the tracks a solo leaves out are ignored', () => {
    const v = clip('c1', SRC1, 0, 1.5, 0);
    assert.equal(word(C.checkCut(cutOf([v], [twin(v, { muted: true })]), wordsOf)).length, 0);
    const mt = cutOf([v], [twin(v)]);
    mt.tracks[1] = { ...mt.tracks[1], muted: true };
    assert.equal(word(C.checkCut(mt, wordsOf)).length, 0);
    const solo = cutOf([v], [twin(v)], [{ id: 'A2', kind: 'audio', name: 'Effects', solo: true, clips: [] }]);
    assert.equal(word(C.checkCut(solo, wordsOf)).length, 0);
  });

  await ok('a clip at another speed is mapped through its in point and speed', () => {
    // at 1.25: the clip reads 0 to 1.85 s of the file, "there." ends at 1.9 → 0.05 s of the file = 0.96 f of film cut
    const v = clip('c1', SRC1, 0, 1.85, 10, { speed: 1.25 });
    const w = word(C.checkCut(cutOf([v], [twin(v)]), wordsOf));
    assert.equal(w.length, 1);
    assert.equal(w[0].tc, C.smpte(10 + 1.85 / 1.25, 24));
    assert.equal(w[0].frames, 1);
    assert.ok(Math.abs(w[0].fix!.to - (1.85 + (6 / 24) * 1.25)) < 1e-9, String(w[0].fix!.to));
    // 1.95 s of the file is 1.25 f of film past the word: clear
    const v2 = clip('c1', SRC1, 0, 1.95, 10, { speed: 1.25 });
    assert.equal(word(C.checkCut(cutOf([v2], [twin(v2)]), wordsOf)).length, 0);
    // at half speed the same 1.85 out leaves 2.4 f cut; carried in sync by a slowed clip on A2 it is clear
    const v3 = clip('c1', SRC1, 0, 1.85, 0, { speed: 0.5 });
    const carry = clip('c1t', SRC1, 1.85, 2.3, 3.7, { speed: 0.5 });
    assert.equal(word(C.checkCut(cutOf([v3], [twin(v3)], [{ id: 'A2', kind: 'audio', name: 'Dialogue 2', clips: [carry] }]), wordsOf)).length, 0);
  });

  await ok('a cleaned copy over its muted original reads the original take\'s words; a long fade the user laid is left alone', () => {
    const v = clip('c1', SRC1, 0, 1.5, 0);
    const clean = { ...twin(v), id: 'c1a-clean', src: `${F}/audio/cleaned/S1-take1-demucs.wav` };
    const r = C.checkCut(cutOf([v], [twin(v, { muted: true })], [{ id: 'A4', kind: 'audio', name: 'Dialogue demucsed', cleanedFrom: 'A1', clips: [clean] }]), wordsOf);
    assert.deepEqual(word(r).map((f) => f.clip), ['c1a-clean']);
    assert.equal(word(C.checkCut(cutOf([v], [twin(v, { fadeOut: 0.5 })]), wordsOf)).length, 0);
    assert.equal(word(C.checkCut(cutOf([v], [twin(v, { fadeOut: 5 / 24 })]), wordsOf)).length, 1);
  });

  await ok('the same frames of a take played twice are found; one shot over another is not', () => {
    const a = clip('c1', SRC1, 0, 2, 0), b = clip('c2', SRC1, 1.75, 3, 2);
    const r = C.checkCut(cutOf([a, b], []), wordsOf);
    const rep = r.faults.filter((f) => f.kind === 'repeat');
    assert.equal(rep.length, 1);
    assert.equal(rep[0].frames, 6);
    assert.equal(rep[0].clip, 'c2');
    // c2 a second later still counts; on V2 over c1 it is an overlay
    assert.equal(C.checkCut(cutOf([a, { ...b, at: 2.9 }], []), wordsOf).faults.filter((f) => f.kind === 'repeat').length, 1);
    const over = C.checkCut(cutOf([a], [], [{ id: 'V2', kind: 'video', name: 'Over 1', clips: [{ ...b, at: 0.5 }] }]), wordsOf);
    assert.equal(over.faults.filter((f) => f.kind === 'repeat').length, 0);
  });

  await ok('black inside a scene: a fault where the shot runs on across it, else under "check these"; between scenes nothing', () => {
    const a = clip('c1', SRC1, 0, 2, 0);
    const r = C.checkCut(cutOf([a, clip('c2', SRC1, 2, 3, 2.5)], []), wordsOf);
    assert.deepEqual(r.faults.map((f) => `${f.kind}:${f.frames}`), ['gap:12']);
    const r2 = C.checkCut(cutOf([a, clip('c2', SRC1, 4, 5, 2.5)], []), wordsOf);
    assert.deepEqual([r2.faults.length, r2.check.map((f) => f.kind)], [0, ['gap-check']]);
    const r3 = C.checkCut(cutOf([a, clip('c2', SRC2, 0, 1, 2.5)], []), wordsOf);
    assert.deepEqual([r3.faults.length, r3.check.length], [0, 0]);
  });

  await ok('a picture clip the render would not draw in full is a fault; half a frame of overlap is not', () => {
    const undrawn = (r: ReturnType<typeof C.checkCut>) => r.faults.filter((f) => (f.kind as string) === 'undrawn');
    // a real cut: a clip ending at frame 46.5 (rounded to 47), the next starting at 46: laid, nothing lost
    const a = clip('a', SRC1, 2.8125, 3.75, 1), b = clip('b', SRC2, 0.875, 2.875, 1.916667);
    assert.equal(undrawn(C.checkCut(cutOf([clip('p', SRC2, 3, 4, 0), a, b], []), wordsOf)).length, 0);
    // three frames of overlap (validateTimeline refuses it; a cut written by hand can carry it): the earlier one is cut short
    const r3 = undrawn(C.checkCut(cutOf([a, { ...b, at: 1.8125 }], []), wordsOf));
    assert.equal(r3.length, 1, JSON.stringify(r3));
    assert.equal(r3[0].clip, 'a');
    assert.equal(r3[0].frames, 3);
    assert.match(r3[0].words, /^00:00:01:00 · V1 a \(S1 · take 1 · a\) is cut short by 3 frames in the render: b \(S2 · take 1 · b\) starts at 00:00:01:20, inside it\./);
    // the later clip starting on the earlier one's first frame: the earlier one is not drawn at all
    const r0 = undrawn(C.checkCut(cutOf([a, { ...b, at: 1 }], []), wordsOf));
    assert.equal(r0.length, 1, JSON.stringify(r0));
    assert.match(r0[0].words, /V1 a .* is not drawn at all: b .* starts at 00:00:01:00, inside it, so the render would not show it \(23 frames\)/);
    // a muted clip and an upper track's clip over another (stacked, both drawn) are not faults
    assert.equal(undrawn(C.checkCut(cutOf([a, { ...b, at: 1.5, muted: true }], [], [{ id: 'V2', kind: 'video', name: 'Over', clips: [{ ...b, id: 'o1', at: 1.2 }, { ...b, id: 'o2', at: 1.4 }] }]), wordsOf)).length, 0);
  });

  await ok('a title card that is not about 2 s is a note; one of 2 s is not', () => {
    const card = (len: number): TimelineClip => ({ id: 'tc', src: `${F}/cut/cards/t.mp4`, in: 0, out: len, at: 0, label: 'Title card · ROME' });
    assert.equal(C.checkCut(cutOf([card(3)], []), wordsOf).notes.filter((x) => x.kind === 'title-card').length, 1);
    assert.equal(C.checkCut(cutOf([card(2.125)], []), wordsOf).notes.filter((x) => x.kind === 'title-card').length, 0);
    assert.match(C.checkCut(cutOf([card(1.5)], []), wordsOf).notes[0].words, /the user's cards run about 2 s/);
  });

  const musicCut = (gainPoints?: { t: number; db: number }[]) => {
    const v = clip('c1', SRC1, 0, 6, 0);
    return cutOf([v], [twin(v)], [{ id: 'A3', kind: 'audio', name: 'Music', clips: [{ id: 'm1', src: `${F}/audio/music/song.wav`, in: 0, out: 6, at: 0, gain: -12, ...(gainPoints ? { gainPoints } : {}) }] }]);
  };

  await ok('the music not dipping under a line is a note; a dip under it is not', () => {
    const flat = C.checkCut(musicCut(), wordsOf);
    assert.equal(flat.notes.filter((x) => x.kind === 'music').length, 3, JSON.stringify(flat.notes));   // "Hello there.", "Friend", "goodbye."
    assert.match(flat.music, /level points/);
    const dipped = C.dipMusic(musicCut(), C.spokenLines(musicCut(), wordsOf), 8);
    const after = C.checkCut({ fps: 24, tracks: dipped.tracks }, wordsOf);
    assert.equal(after.notes.filter((x) => x.kind === 'music').length, 0, JSON.stringify(after.notes));
  });

  await ok('the dip helper: -depth from 0.25 s before a line to 0.25 s after, 0.25 s ramps, dips under 0.5 s apart joined, the user\'s own levels kept', () => {
    const lines = C.spokenLines(musicCut(), wordsOf);
    assert.deepEqual(lines.map((l) => [l.s, l.e]), [[0.5, 1.9], [3, 3.6], [4.2, 5]]);
    const d = C.dipMusic(musicCut([{ t: 0, db: 0 }, { t: 6, db: -6 }]), lines, 10);
    assert.deepEqual(d.regions, [{ s: 0.25, e: 2.15 }, { s: 2.75, e: 5.25 }]);
    const m = d.tracks.find((t) => t.id === 'A3')!.clips[0];
    const at = (t: number) => C.levelAt({ ...m, gain: 0 }, t);
    const own = (t: number) => -t;        // the user's slope: 0 to -6 dB over 6 s
    assert.ok(Math.abs(at(1) - (own(1) - 10)) < 0.02, String(at(1)));
    assert.ok(Math.abs(at(0.125) - (own(0.125) - 5)) < 0.02, String(at(0.125)));    // half way down the ramp
    assert.ok(Math.abs(at(2.45) - own(2.45)) < 0.02, String(at(2.45)));              // between the two dips
    assert.ok(Math.abs(at(5.9) - own(5.9)) < 0.02, String(at(5.9)));
    // two lines 0.3 s apart are one dip
    const near = C.dipMusic(musicCut(), [{ s: 1, e: 2, text: 'a' }, { s: 2.8, e: 3, text: 'b' }], 6);
    assert.deepEqual(near.regions, [{ s: 0.75, e: 3.25 }]);
    // and under a title card
    const withCard = musicCut();
    withCard.tracks[0].clips = [{ id: 'tc', src: `${F}/cut/cards/t.mp4`, in: 0, out: 2, at: 0, label: 'Title card · X' }];
    assert.deepEqual(C.dipMusic(withCard, [], 6).regions, [{ s: 0, e: 2 }]);
  });

  await ok('the fix, the next clip on the track in the way: the missing end goes on Dialogue 2, every other clip as it was', () => {
    const a = clip('c1', SRC1, 0, 1.5, 0), b = clip('c2', SRC2, 0, 2, 1.5);
    const cut = cutOf([a, b], [twin(a), twin(b)]);
    const r = C.checkCut(cut, wordsOf);
    const asTl = (tr: TimelineTrack[]): Timeline => ({ version: 'w', at: '', fps: 24, width: 480, height: 854, tracks: tr, markers: [] });
    const fx = C.fixWords(cut, r, wordsOf, { partnerOf: (tr, t, c) => M.partnerOf(asTl(tr), { trackId: t, clipId: c }), sideTrack: (tr, t, f, to) => M.sideTrack(asTl(tr), t, f, to) });
    assert.equal(fx.done.length, 1, JSON.stringify(fx));
    const side = fx.tracks.find((t) => t.name === 'Dialogue 2')!;
    assert.ok(side, 'Dialogue 2 made');
    const tail = side.clips[0];
    assert.deepEqual([tail.src, tail.in, tail.at, tail.fadeOut], [SRC1, 1.5, 1.5, 0.208333]);
    assert.equal(Math.round((tail.out - tail.in) * 24), 15);
    assert.deepEqual(fx.tracks.filter((t) => t.id !== side.id), cut.tracks, 'every other clip as it was');
    assert.equal(word(C.checkCut({ fps: 24, tracks: fx.tracks }, wordsOf)).length, 0);
  });

  await ok('the fix never runs into the next word: it stops where that word starts', () => {
    // "Friend" (3.0–3.6) chopped at 3.4; "goodbye." starts 4.2: 0.2 s + 5 f fits. Make the next word start right after
    const w = { ...words };
    words[T1] = [{ text: 'Friend', start: 3.0, end: 3.6 }, { text: 'goodbye.', start: 3.65, end: 4.2 }];
    const v = clip('c1', SRC1, 2.5, 3.4, 0);
    const cut = cutOf([v], [twin(v)]);
    const fx = C.fixWords(cut, C.checkCut(cut, wordsOf), wordsOf);
    const a = fx.tracks.find((t) => t.id === 'A1')!.clips[0];
    assert.ok(a.out <= 3.65 + 1e-6 && a.out >= 3.6, String(a.out));
    Object.assign(words, w);
  });

  // ---- the synthetic film: real files, the real drop path
  for (const d of [T1, T2]) mkdirSync(path.join(dir, d), { recursive: true });
  mkdirSync(path.join(dir, 'cut', 'renders'), { recursive: true });
  writeFileSync(path.join(repo, 'films.txt'), `${slug}\n`);
  const take = (file: string) => execFileSync(FFMPEG, ['-hide_banner', '-v', 'error', '-f', 'lavfi', '-i', 'color=c=black:s=480x854:r=24:d=6', '-f', 'lavfi', '-i', 'sine=frequency=220:sample_rate=48000:duration=6',
    '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '128k', '-shortest', '-y', file]);
  take(path.join(dir, T1, 'S1-take1-480p.mp4'));
  take(path.join(dir, T2, 'S2-take1-480p.mp4'));
  writeFileSync(path.join(dir, T1, 'stt.json'), JSON.stringify(W1.map((w) => ({ ...w, type: 'word' }))));
  writeFileSync(path.join(dir, T2, 'stt.json'), JSON.stringify({ words: [...W2.map((w) => ({ ...w, type: 'word' })), { text: '[door slams]', start: 1.5, end: 3, type: 'word' }] }));
  // v1: S1 in two shots, the first chopping "there." (an old fault), the second whole
  const v1: Timeline = {
    version: 'v1', fps: 24, width: 480, height: 854, at: '2026-12-14T00:00:00Z', markers: [{ at: 1, text: 'here' }],
    tracks: [
      { id: 'V1', kind: 'video', name: 'Picture', clips: [clip('c1', SRC1, 0, 1.5, 0), clip('c2', SRC1, 2.5, 6, 1.5)] },
      { id: 'A1', kind: 'audio', name: 'Dialogue', clips: [clip('c1a', SRC1, 0, 1.5, 0), clip('c2a', SRC1, 2.5, 6, 1.5)] },
    ],
  };
  writeFileSync(path.join(dir, 'cut', 'v1.json'), JSON.stringify(v1, null, 1) + '\n');

  const Tl = await import('../src/server/edit/timeline');
  const Drop = await import('../src/server/edit/alma-drop');
  const Wk = await import('../src/server/edit/working');
  const Files = await import('../src/server/edit/cut-check-files');
  const film = await Tl.cutFilm(slug);
  await Wk.ensureWorking(Wk.diskStore(film));
  let stamp = 0;
  const rev = () => (JSON.parse(readFileSync(path.join(dir, 'cut', 'working.json'), 'utf8')) as { rev: number }).rev;
  const drop = async (tracks: TimelineTrack[], note: string) => {
    const f = path.join(dir, 'cut', 'alma', `20261214-1000${String(stamp++).padStart(2, '0')}.json`);
    mkdirSync(path.dirname(f), { recursive: true });
    writeFileSync(f, JSON.stringify({ basedOnRev: rev(), note, tracks, markers: v1.markers }));
    const t0 = performance.now();
    const a = (await Drop.takeIn(film, f)).answer!;
    return { a, ms: performance.now() - t0 };
  };
  const withEnd = (out: number) => { const t = JSON.parse(JSON.stringify(v1.tracks)) as TimelineTrack[]; for (const tr of t) tr.clips[1].out = out; return t; };

  await ok('a drop\'s answer carries the chopped words it made, and not the ones the cut had before it', async () => {
    const { a } = await drop(withEnd(4.5), 'S1 shot 2 tail trimmed to 00:00:03:12');   // now inside "goodbye."
    assert.equal(a.taken, true, JSON.stringify(a));
    assert.ok(a.taken && a.cutCheck && a.cutCheck.length === 1, JSON.stringify(a));
    assert.match(a.taken ? a.cutCheck![0] : '', /^A word is chopped: 00:00:03:12 · A1 c2a .*“goodbye\.”.*carry this clip's sound/);
    // the next drop keeps the chop: nothing new to say
    const { a: b } = await drop([...withEnd(4.5), { id: 'A2', kind: 'audio', name: 'Effects', clips: [] }], 'A2 Effects added');
    assert.equal(b.taken, true, JSON.stringify(b));
    assert.equal(b.taken && b.cutCheck, undefined, JSON.stringify(b));
  });

  const cli = (...a: string[]) => execFileSync(process.execPath, [path.join(process.cwd(), 'node_modules/tsx/dist/cli.mjs'), 'scripts/cut-check.ts', '--film', slug, '--repo', repo, ...a], { encoding: 'utf8', env: { ...process.env } });
  const drops = () => readdirSync(path.join(dir, 'cut', 'alma')).filter((x) => !x.endsWith('.answer.json'));

  await ok('the command lists the faults; --json gives them for programs; it writes nothing', () => {
    const before = drops().length;
    const out = cli();
    assert.match(out, /Faults \(2\)/);
    assert.match(out, /“there\.”/);
    assert.match(out, /“goodbye\.”/);
    const j = JSON.parse(cli('--json')) as { faults: { kind: string }[] };
    assert.deepEqual(j.faults.map((f) => f.kind), ['word-end', 'word-end']);
    assert.equal(drops().length, before);
  });

  await ok('--fix-words --dry prints the carries and the check after them, and writes nothing', () => {
    const before = drops().length;
    const out = cli('--fix-words', '--dry');
    assert.match(out, /Carries 2:/);
    assert.match(out, /“there\.” at 00:00:01:12 \(its end, 15 f, on A3 Dialogue 2, 5 f fade out\)/, out);
    assert.match(out, /“goodbye\.” at 00:00:03:12 \(A1 c2a 17 f on, 5 f fade out\)/, out);
    assert.match(out, /After it the check finds no chopped word\./);
    assert.match(out, /Dry run: nothing written/);
    assert.equal(drops().length, before);
  });

  await ok('--fix-words writes one drop; the harness takes it; after it the check is clean, the pictures unchanged', async () => {
    const before = drops();
    cli('--fix-words', '--wait', '1');
    const made = drops().filter((x) => !before.includes(x));
    assert.equal(made.length, 1, JSON.stringify(made));
    const a = (await Drop.takeIn(film, path.join(dir, 'cut', 'alma', made[0]))).answer!;
    assert.equal(a.taken, true, JSON.stringify(a));
    assert.equal(a.taken && a.cutCheck, undefined);
    const w = JSON.parse(readFileSync(path.join(dir, 'cut', 'working.json'), 'utf8')) as Timeline;
    const { report } = await Files.checkFilmCut(dir, w);
    assert.equal(report.faults.length, 0, JSON.stringify(report.faults));
    const pic = w.tracks.find((t) => t.id === 'V1')!.clips;
    assert.deepEqual(pic.map((c) => [c.in, c.out, c.at]), [[0, 1.5, 0], [2.5, 4.5, 1.5]]);
    // c2's sound runs on past its picture in place: the two set apart; c1's end went beside it, c1 still linked
    assert.deepEqual(pic.map((c) => !!c.unlinked), [false, true]);
    const side = w.tracks.find((t) => t.name === 'Dialogue 2')!;
    assert.deepEqual(side.clips.map((c) => [c.in, c.at, c.fadeOut]), [[1.5, 1.5, 0.208333]]);
  });

  await ok('a check that throws, or one slower than its budget, leaves the drop taken and answered as before', async () => {
    const run = Drop.dropCheck.run;
    try {
      Drop.dropCheck.run = async () => { throw new Error('boom'); };
      const { a } = await drop(withEnd(4), 'S1 shot 2 tail trimmed');
      assert.equal(a.taken, true, JSON.stringify(a));
      assert.equal(a.taken && a.version !== undefined, true);
      assert.equal(a.taken && a.cutCheck, undefined);
      Drop.dropCheck.run = () => new Promise((r) => setTimeout(() => r(['late']), 3000));
      const { a: b, ms } = await drop(withEnd(3.9), 'S1 shot 2 tail trimmed again');
      assert.equal(b.taken, true, JSON.stringify(b));
      assert.equal(b.taken && b.cutCheck, undefined);
      assert.ok(ms < Drop.dropCheck.budgetMs + 1500, `${ms} ms`);
    } finally { Drop.dropCheck.run = run; }
    const log = readFileSync(path.join(root, 'harness', 'writes.log'), 'utf8');
    assert.match(log, /cut check\terror\t.*\tboom/);
    assert.match(log, /cut check\tskipped/);
  });

  await ok('what the check adds to a drop\'s take-in, measured', async () => {
    const run = Drop.dropCheck.run;
    const times: number[] = [], bare: number[] = [];
    for (let i = 0; i < 4; i++) times.push((await drop(withEnd(4 - i * 0.25), `trim ${i}`)).ms);
    Drop.dropCheck.run = async () => [];
    try { for (let i = 0; i < 4; i++) bare.push((await drop(withEnd(5.5 - i * 0.25), `trim b${i}`)).ms); } finally { Drop.dropCheck.run = run; }
    const med = (x: number[]) => [...x].sort((p, q) => p - q)[Math.floor(x.length / 2)];
    console.log(`   take-in with the check ${med(times).toFixed(0)} ms, without ${med(bare).toFixed(0)} ms (median of 4)`);
    assert.ok(med(times) - med(bare) < 250, `${med(times)} vs ${med(bare)}`);
  });
}

main().then(() => { console.log(`\n${n} checks passed`); }, (e) => { console.error(e); process.exitCode = 1; })
  .finally(() => { if (existsSync(root)) rmSync(root, { recursive: true, force: true }); });
