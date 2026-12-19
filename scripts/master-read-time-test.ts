// npm run master-read-time:test
// A master judged against the moment it read its sources (The Lighthouse: the master of v55 began at
// 20:34:25, S1-take4-1080p.mp4 landed at 20:35, the master finished at 20:37 from the upscaled file and was then read as
// up to date). Covered: masters.ts masterAge with PictureMade.sourcesAt (a file landed before the read, between the read
// and the finish, after the finish; an old record without it, as before) and PictureMade.files (a shot that would now
// use another file); server/edit/fullsize.ts settlingMs on a temporary folder (a file written a moment ago is waited
// for); the words of scripts/render-wait.ts when the master it answers with was not made by this ask. And: a clip ending half a frame past the next one's start is laid, not dropped (the layout, the player, the pieces and
// the render's graph agree; a real overlap is refused), and the loudness pass keeps the best try under the ceiling.
// Reads and writes a temporary folder only.
import { mkdtempSync, mkdirSync, readFileSync, rmSync, utimesSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import type { PictureMade, Timeline } from '../src/server/types';
import { masterAge, ownFiles } from '../src/components/edit/masters';
import { pictureLooks, picturePieces, pictureMade, SETTLE_MS, videoLayout, type FullInfo } from '../src/components/edit/fullsize';
import { pictureAt } from '../src/components/edit/model';
import { filmTargetOf } from '../src/server/edit/timeline';
import { settlingMs } from '../src/server/edit/fullsize';
import { keptWords, madeByWords } from './render-wait';

let bad = 0, n = 0;
const ok = (name: string, cond: boolean, got?: unknown): void => { n++; if (!cond) { bad++; console.error(`✗ ${name}${got === undefined ? '' : `: ${JSON.stringify(got)}`}`); } else console.log(`ok · ${name}`); };

async function main(): Promise<void> {
  // ---- masterAge: one shot, its upscaled file used; its own 1080p lands at some moment
  const READ = '2026-12-15T20:34:25.000Z', FINISH = '2026-12-15T20:37:00.000Z';
  const beforeRead = '2026-12-15T20:30:00.000Z', between = '2026-12-15T20:35:00.000Z', afterFinish = '2026-12-15T20:40:00.000Z';
  const cut: Timeline = { version: 'v55', fps: 24, width: 1080, height: 1920, at: READ, markers: [], tracks: [{ id: 'V1', kind: 'video', name: 'Picture', clips: [
    { id: 'a', src: 'x/S1-take4-480p.mp4', in: 0, out: 2, at: 0 }] }] };
  const upscaledInfo = (t: string): FullInfo => ({ bases: [], takes: {}, upscaled: { 'x/S1-take4-480p.mp4': 'x/S1-take4-1080p-up.mp4' }, label: 'upscaled', times: { 'x/S1-take4-1080p-up.mp4': t } });
  const takeInfo = (t: string): FullInfo => ({ bases: [], takes: { 'x/S1-take4-480p.mp4': 'x/S1-take4-1080p.mp4' }, upscaled: { 'x/S1-take4-480p.mp4': 'x/S1-take4-1080p-up.mp4' }, label: 'upscaled',
    times: { 'x/S1-take4-1080p.mp4': t, 'x/S1-take4-1080p-up.mp4': beforeRead } });
  const now = (info: FullInfo) => { const pieces = picturePieces(cut, info); return { pieces, made: pictureMade(pieces), times: info.times }; };
  // what the master recorded: made from the upscaled file, its sources read at READ
  const usedPieces = picturePieces(cut, upscaledInfo(beforeRead));
  const old: PictureMade = pictureMade(usedPieces);
  const rec: PictureMade = { ...old, sourcesAt: READ };
  const recFiles: PictureMade = { ...rec, files: ownFiles(usedPieces) };
  ok('ownFiles names the file each shot was drawn from', JSON.stringify(recFiles.files) === JSON.stringify({ 'x/S1-take4-480p.mp4': 'x/S1-take4-1080p-up.mp4' }), recFiles.files);

  // the times alone (a record without files)
  const landedBefore = masterAge({ version: 'v55', at: FINISH, picture: rec }, now(upscaledInfo(beforeRead)));
  ok('a file landed before the read, the one it used: up to date', landedBefore.state === 'fresh', landedBefore);
  const landedBetween = masterAge({ version: 'v55', at: FINISH, picture: rec }, now(takeInfo(between)));
  ok('a file landed between the read and the finish: out of date', landedBetween.state === 'stale' && landedBetween.reason === 'The master of v55 was made before 1 take got its full-size picture', landedBetween);
  const landedAfter = masterAge({ version: 'v55', at: FINISH, picture: rec }, now(takeInfo(afterFinish)));
  ok('a file landed after the finish: out of date', landedAfter.state === 'stale' && /before 1 take got its full-size picture/.test(landedAfter.reason ?? ''), landedAfter);
  // an old record (no sourcesAt): as before, judged against `at`, the finish
  const oldBetween = masterAge({ version: 'v55', at: FINISH, picture: old }, now(takeInfo(between)));
  ok('an old record: a file landed between read and finish reads as before (up to date, the fault kept for old records)', oldBetween.state === 'fresh', oldBetween);
  const oldAfter = masterAge({ version: 'v55', at: FINISH, picture: old }, now(takeInfo(afterFinish)));
  ok('an old record: a file landed after the finish is out of date, as before', oldAfter.state === 'stale' && oldAfter.reason === 'The master of v55 was made before 1 take got its full-size picture', oldAfter);
  const oldSame = masterAge({ version: 'v55', at: FINISH, picture: old }, now(upscaledInfo(beforeRead)));
  ok('an old record, nothing new: up to date', oldSame.state === 'fresh', oldSame);

  // the files it used: another file now is out of date whatever the times say (the 1080p dated before the read)
  const otherFile = masterAge({ version: 'v55', at: FINISH, picture: recFiles }, now(takeInfo(beforeRead)));
  ok('a shot that would now use another file: out of date, naming both files', otherFile.state === 'stale'
    && otherFile.reason === 'The master of v55 was made from S1-take4-1080p-up.mp4, and that shot would now use S1-take4-1080p.mp4', otherFile);
  const otherBetween = masterAge({ version: 'v55', at: FINISH, picture: recFiles }, now(takeInfo(between)));
  ok('the same shot is named once, by its file, not again by its time', otherBetween.reason === otherFile.reason, otherBetween);
  const sameFile = masterAge({ version: 'v55', at: FINISH, picture: recFiles }, now(upscaledInfo(beforeRead)));
  ok('the same file as it used: up to date', sameFile.state === 'fresh', sameFile);

  // ---- settlingMs: a full-size file written a moment ago is waited for, one written long ago is not
  const root = mkdtempSync(path.join(os.tmpdir(), 'master-read-time-test-'));
  try {
    const repo = path.join(root, 'repo');
    const dir = path.join(repo, 'assets', 'films', 'f1');
    mkdirSync(path.join(dir, 'x'), { recursive: true });
    const film = filmTargetOf('f1', dir, repo);
    writeFileSync(path.join(dir, 'x/S1-take4-480p.mp4'), 'x');
    writeFileSync(path.join(dir, 'x/S1-take4-1080p-up.mp4'), 'x');
    const old = new Date(Date.now() - 60_000);
    utimesSync(path.join(dir, 'x/S1-take4-1080p-up.mp4'), old, old);
    ok('nothing written lately: no wait', (await settlingMs(film, cut)) === 0);
    writeFileSync(path.join(dir, 'x/S1-take4-1080p.mp4'), 'x');
    const w = await settlingMs(film, cut);
    ok('a take\'s 1080p written a moment ago: wait until it has rested', w > 0 && w <= SETTLE_MS, w);
    const ahead = new Date(Date.now() + 3600_000);
    utimesSync(path.join(dir, 'x/S1-take4-1080p.mp4'), ahead, ahead);
    ok('a file dated ahead of the clock waits SETTLE_MS at most', (await settlingMs(film, cut)) === SETTLE_MS);
  } finally {
    rmSync(root, { recursive: true, force: true });
  }

  // ---- a clip ending half a frame past the next one's start (a real cut: frame 1558.5 against 1558, the
  // next shot dropped whole and 8.1 s of black in the master). The later clip wins its start frame, the earlier is cut
  // short by that frame; the master's layout, the page's player (pictureAt) and the 480p's pieces all say the same
  {
    const half: Timeline = { version: 'v65', fps: 24, width: 1080, height: 1920, at: READ, markers: [], tracks: [{ id: 'V1', kind: 'video', name: 'Picture', clips: [
      { id: 'p0', src: 'x/P0-480p.mp4', in: 0, out: 1, at: 0 },
      { id: 'real', src: 'x/REAL-480p.mp4', in: 2.8125, out: 3.75, at: 1 },            // 22.5 frames from frame 24: ends at 46.5, rounded to 47
      { id: 'window', src: 'x/WINDOW-480p.mp4', in: 0.875, out: 2.875, at: 1.916667 },  // starts at frame 46
    ] }] };
    const L = videoLayout(half)[0];
    ok('the half-frame overlap: every clip of the lowest track is laid, none skipped', L.clips.map((e) => e.c.id).join(',') === 'p0,real,window', L.clips.map((e) => e.c.id));
    const real = L.clips.find((e) => e.c.id === 'real'), win = L.clips.find((e) => e.c.id === 'window');
    ok('the earlier clip ends where the later one starts (cut short by 1 frame), the later starts on its own frame', real?.start === 24 && real?.n === 22 && win?.start === 46 && win?.n === 48, { real: [real?.start, real?.n], win: [win?.start, win?.n] });
    const looks = pictureLooks(half, 94);
    const blacks = looks.map((l, f) => (l === 'black' ? f : -1)).filter((f) => f >= 0);
    ok('no frame of the plan is black (before: frames 47 to 93, the whole later shot)', blacks.length === 0, blacks.length ? `${blacks.length} black from ${blacks[0]}` : 0);
    const disagree: number[] = [];
    for (let f = 0; f < 94; f++) if (!looks[f].startsWith(pictureAt(half, f)?.clip.src ?? '-')) disagree.push(f);
    ok('the player (pictureAt) and the render\'s plan show the same clip on every frame, the overlap frame 46 included', disagree.length === 0 && pictureAt(half, 46)?.clip.id === 'window', disagree);
    const pieces = picturePieces(half);
    ok('the 480p pieces: the later clip from frame 46, its first source frame there', pieces.some((p) => p.clip.id === 'window' && p.from === 46 && Math.abs(p.t0 - 0.875) < 1e-9) && pieces.some((p) => p.clip.id === 'real' && p.to === 46), pieces.map((p) => [p.clip.id, p.from, p.to, p.t0]));

    // the render's own graph on the same cut (no file is read for a 480p graph of picture only)
    const g = mkdtempSync(path.join(os.tmpdir(), 'master-skip-test-'));
    try {
      process.env.HARNESS_DIR = path.join(g, 'harness');
      const R = await import('../src/server/edit/render');
      const film = filmTargetOf('f1', path.join(g, 'repo', 'assets', 'films', 'f1'), path.join(g, 'repo'));
      const s1 = path.join(g, 's1');
      mkdirSync(s1, { recursive: true });
      const graph = await R.buildGraph(film, half, 'proxy', path.join(s1, 'out.mp4'), s1);
      const script = readFileSync(path.join(s1, 'filter.txt'), 'utf8');
      ok('the render draws the later clip, and no black gap', graph.inputArgs.some((a) => a.endsWith('WINDOW-480p.mp4')) && /V1: 3 clips \+ 0 black gaps/.test(graph.summary.join('\n')), graph.summary);
      ok('the earlier clip is cut to 22 frames in the graph', /trim=end_frame=22,/.test(script), script.split('\n').find((x) => x.includes('REAL')) ?? script.slice(0, 300));
      ok('the log says the earlier clip was cut short by rounding, naming both', graph.summary.some((x) => /^V1: real ends 0\.021 s into window \(rounding\): cut short by 1 frame to end where window starts, at 00:00:01:22$/.test(x)), graph.summary);
      // a real overlap (three frames, which validateTimeline refuses): the render refuses, naming the clips and times
      const over: Timeline = { ...half, tracks: [{ ...half.tracks[0], clips: half.tracks[0].clips.map((c) => (c.id === 'window' ? { ...c, at: 1.8125 } : c)) }] };
      const s2 = path.join(g, 's2');
      mkdirSync(s2, { recursive: true });
      const err = await R.buildGraph(film, over, 'proxy', path.join(s2, 'out.mp4'), s2).then(() => '', (e: Error) => e.message);
      ok('a real overlap is refused with a plain reason, naming the clips', /^the picture cannot be laid: on V1 window starts at 00:00:01:20, 3 frames before real ends \(1 to 1\.938 s\)\. .*nothing rendered$/.test(err), err);
    } finally {
      rmSync(g, { recursive: true, force: true });
    }
  }

  // ---- the loudness pass keeps the best try that fits the ceiling (a cut's six passes)
  {
    const RO = await import('../src/server/edit/render-options') as Record<string, unknown>;
    const kept = RO.keptLoudnessTry as ((t: { i: number; tp: number }[], target: number, ceiling: number) => number) | undefined;
    const v64 = [{ i: -14.5, tp: -0.8 }, { i: -14.6, tp: -0.3 }, { i: -14.8, tp: -1.9 }, { i: -14.4, tp: -0.4 }, { i: -14.7, tp: -2.4 }, { i: -14.3, tp: 0.6 }];
    ok('v64: pass 5 is kept (-14.7 LUFS at -2.4 dBTP), not the failed sixth', kept?.(v64, -14, -1) === 4, kept?.(v64, -14, -1));
    ok('no pass under the ceiling: none kept', kept?.([{ i: -14, tp: -0.5 }, { i: -14.2, tp: 0.1 }], -14, -1) === -1);
    ok('the last pass fits and is closest: it is kept', kept?.([{ i: -15, tp: -2 }, { i: -14.1, tp: -1.2 }], -14, -1) === 1);
    ok('a tie on loudness: the lower peak', kept?.([{ i: -14.2, tp: -1.1 }, { i: -13.8, tp: -1.5 }], -14, -1) === 1);
  }

  // ---- render-wait's words
  const T =Date.parse('2026-12-15T20:40:00.000Z');
  ok('made for this ask: nothing added', madeByWords({ ask: true, asked: T, began: T + 2000, waitStart: T - 100 }) === '');
  const early = madeByWords({ ask: true, asked: T, began: T - 800, waitStart: T - 900 });
  ok('began just before this ask: said not made by it', /^ \(not made by this ask: its render began at 2026-12-15T20:39:59\.200Z, 1 s before the ask/.test(early) && /ask again now that it is done/.test(early), early);
  const marker = Date.parse('2026-12-15T18:00:00.000Z');
  const noAsk = madeByWords({ ask: false, asked: marker, marker, began: marker + 60_000, waitStart: T });
  ok('--no-ask, a render after an older marker, done before the wait: says so', noAsk === ' (no ask was written now (--no-ask): it answers the marker of 2026-12-15T18:00:00.000Z; its render began at 2026-12-15T18:01:00.000Z, and was done before this wait started)', noAsk);
  const noAskLater = madeByWords({ ask: false, asked: marker, marker, began: T + 5000, waitStart: T });
  ok('--no-ask, a render that began during the wait: names the marker it answers', /answers the marker of 2026-12-15T18:00:00\.000Z; its render began at 2026-12-15T20:40:05\.000Z\)$/.test(noAskLater), noAskLater);
  const noMarker = madeByWords({ ask: false, asked: T, began: T + 5000, waitStart: T });
  ok('--no-ask without a marker: says there is none', /there is no marker/.test(noMarker), noMarker);
  ok('kept, after this ask: up to date', keptWords({ ask: true }) === ' is up to date: the app made no new one, the one there is the answer');
  ok('kept, --no-ask: no ask was written, after the marker of …', /no ask was written now \(--no-ask\), and the app made no new one after the marker of 2026-12-15T18:00:00\.000Z/.test(keptWords({ ask: false, marker })));
  ok('kept, --no-ask, no marker: the app was not asked', /was not asked for a new one/.test(keptWords({ ask: false })));

  console.log(`\n${n - bad} of ${n} checks passed`);
  if (bad) process.exit(1);
}

main().catch((e) => { console.error(e); process.exit(1); });
