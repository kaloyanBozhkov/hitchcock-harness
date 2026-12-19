// npm run master-read-time:test
// A master judged against the moment it read its sources (The Lighthouse: the master of v55 began at
// 20:34:25, S1-take4-1080p.mp4 landed at 20:35, the master finished at 20:37 from the upscaled file and was then read as
// up to date). Covered: masters.ts masterAge with PictureMade.sourcesAt (a file landed before the read, between the read
// and the finish, after the finish; an old record without it, as before) and PictureMade.files (a shot that would now
// use another file); server/edit/fullsize.ts settlingMs on a temporary folder (a file written a moment ago is waited
// for); the words of scripts/render-wait.ts when the master it answers with was not made by this ask.
// Reads and writes a temporary folder only.
import { mkdtempSync, mkdirSync, rmSync, utimesSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import type { PictureMade, Timeline } from '../src/server/types';
import { masterAge, ownFiles } from '../src/components/edit/masters';
import { picturePieces, pictureMade, SETTLE_MS, type FullInfo } from '../src/components/edit/fullsize';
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

  // ---- render-wait's words
  const T = Date.parse('2026-12-15T20:40:00.000Z');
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
