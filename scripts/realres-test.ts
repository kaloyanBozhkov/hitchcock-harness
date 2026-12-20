// npx tsx scripts/realres-test.ts
// A take's size by its real picture, not its name: a take made at 1920x1080 can land as "…-480p.mp4" and must not
// show as 480p. Checked: the size class from sizes and from names (the name only a hint); and, on three tiny files made
// here with ffmpeg in a temp folder (a 1920x1080 file named -480p, a real 854x480 one, and a full-size -480p with a
// -1080p copy beside it), what the 1080p view, the badge, the upscale offers and the master are given by
// readFullSize: the full-size take is its own original, the small one is still scaled up, the pair is counted once.
// One line per check, a summary line, exit 1 when any check fails. Writes only in the OS temp folder.
import { execFileSync } from 'node:child_process';
import { mkdtempSync, mkdirSync, readFileSync, rmSync, utimesSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { atCutSize, clipMarks, hasOwnFull, madeFull, picturePieces, pictureMade, resClass, scaledUpWords } from '../src/components/edit/fullsize';
import { liveMarks } from '../src/components/edit/marks';
import { readFullSize } from '../src/server/edit/fullsize';
import { diskStore, ensureWorking, step } from '../src/server/edit/working';
import { FFMPEG } from '../src/server/edit/probe';
import type { FilmTarget } from '../src/server/actions/film';
import type { Timeline } from '../src/server/types';

let bad = 0, n = 0;
const ok = (name: string, cond: boolean, got?: unknown): void => {
  n++;
  if (cond) console.log(`ok · ${name}`);
  else { bad++; console.error(`✗ ${name}${got === undefined ? '' : `: ${JSON.stringify(got)}`}`); }
};

// ---- the size class, pure
ok('1920x1080 is 1080p', resClass({ width: 1920, height: 1080 }) === '1080p');
ok('1080x1920 (portrait) is 1080p', resClass({ width: 1080, height: 1920 }) === '1080p');
ok('854x480 is 480p', resClass({ width: 854, height: 480 }) === '480p');
ok('480x854 (portrait) is 480p', resClass({ width: 480, height: 854 }) === '480p');
ok('1280x720 is 720p', resClass({ width: 1280, height: 720 }) === '720p');
ok('the real size beats the name', resClass({ width: 1920, height: 1080 }, 'S9-take5-480p.mp4') === '1080p');
ok('no probe: the name is the hint (-480p)', resClass(undefined, 'S9-take5-480p.mp4') === '480p');
ok('no probe: the name is the hint (-1080p-up)', resClass(undefined, 'S6-take1-1080p-up.mp4') === '1080p');
ok('no probe and no size in the name: unknown', resClass(undefined, 'title.mp4') === undefined);
ok('a 1080p file is at a 1920x1080 cut\'s size', atCutSize('1080p', { width: 1920, height: 1080 }));
ok('a 480p file is not', !atCutSize('480p', { width: 1920, height: 1080 }));
ok('an unknown size is not', !atCutSize(undefined, { width: 1920, height: 1080 }));

// ---- on real files
const tmp = mkdtempSync(path.join(os.tmpdir(), 'realres-'));
const film: FilmTarget = { slug: 'realres', repo: tmp, dir: path.join(tmp, 'assets/films/realres'), title: 'realres', show: (p: string) => p } as unknown as FilmTarget;
const make = (rel: string, w: number, h: number) => {
  const f = path.join(film.dir, rel);
  mkdirSync(path.dirname(f), { recursive: true });
  execFileSync(FFMPEG, ['-v', 'error', '-f', 'lavfi', '-i', `color=c=gray:s=${w}x${h}:r=24:d=2`, '-pix_fmt', 'yuv420p', '-y', f]);
  // made a minute ago: a full-size file counts only once it has rested (server/edit/fullsize.ts SETTLE_MS)
  const ago = new Date(Date.now() - 60_000);
  utimesSync(f, ago, ago);
};
const BIG = 'generations/S9/takes/take5/S9-take5-480p.mp4';        // made at 1920x1080, named -480p
const SMALL = 'generations/S6/takes/take1/S6-take1-480p.mp4';      // a real 854x480
const PAIR = 'generations/S1/takes/take1/S1-take1-480p.mp4';       // full size, with a -1080p copy beside it
async function main(): Promise<void> {
try {
  make(BIG, 1920, 1080);
  make(SMALL, 854, 480);
  make(PAIR, 1920, 1080);
  make(PAIR.replace('-480p.', '-1080p.'), 1920, 1080);
  const src = (r: string) => `assets/films/realres/${r}`;
  const clip = (id: string, r: string, at: number) => ({ id, src: src(r), at, in: 0, out: 2 });
  const tl = {
    version: 'v1', fps: 24, width: 1920, height: 1080,
    tracks: [{ id: 'V1', kind: 'video', name: 'V1', clips: [clip('a', BIG, 0), clip('b', SMALL, 2), clip('c', PAIR, 4)] }],
  } as unknown as Timeline;
  const info = await readFullSize(film, [tl]);
  ok('sizes by the real picture', info.sizes?.[src(BIG)] === '1080p' && info.sizes?.[src(SMALL)] === '480p' && info.sizes?.[src(PAIR)] === '1080p', info.sizes);
  ok('the full-size -480p is its own original', info.originals?.[src(BIG)] === src(BIG), info.originals);
  ok('the real 480p has no full-size file', !info.takes[src(SMALL)] && !info.originals?.[src(SMALL)] && !info.upscaled?.[src(SMALL)]);
  ok('the pair uses its -1080p copy, once', info.takes[src(PAIR)] === src(PAIR.replace('-480p.', '-1080p.')) && !info.originals?.[src(PAIR)], { takes: info.takes, originals: info.originals });
  const pieces = picturePieces(tl, info);
  const marks = clipMarks(pieces);
  ok('the 1080p view plays the full-size take from the clip itself', pieces.some((p) => p.clip.id === 'a' && p.kind === 'original' && p.src === src(BIG)));
  ok('marks: full-size take not "small", the 480p one is, the pair is the take', marks.get('a')?.kind === 'original' && marks.get('b')?.kind === 'small' && marks.get('c')?.kind === 'take', [...marks]);
  ok('the badge reads 1080p for both full-size takes, not for the 480p', madeFull(info, src(BIG)) && madeFull(info, src(PAIR)) && !madeFull(info, src(SMALL)));
  ok('no upscale or redo offered for a take already full size', hasOwnFull(info, src(BIG)) && hasOwnFull(info, src(PAIR)) && !hasOwnFull(info, src(SMALL)));
  const made = pictureMade(pieces);
  const shots = Object.fromEntries(made.sources.map((s) => [s.kind, s.shots]));
  ok('the master: 1 shot from the original, 1 from the take, 1 scaled up (3 in all)', shots.original === 1 && shots.take === 1 && shots.small === 1 && made.shots === 3, shots);
  ok('before a master: only the real 480p is scaled up', scaledUpWords(made) === '1 shot has no full-size picture and will be scaled up from 480p', scaledUpWords(made));
  const mk = (r: string) => ({ src: src(r), take: r, markedAt: '', cut: 'v1', shots: [] });
  ok('a Seedance mark on a full-size take goes; on the 480p one it stays', liveMarks([mk(BIG), mk(SMALL), mk(PAIR)], info).map((m) => m.src).join() === src(SMALL));
  // without a probe (the file gone): the name is the hint, as before
  const gone = { ...tl, tracks: [{ ...tl.tracks[0], clips: [clip('z', 'generations/S0/takes/take1/S0-take1-480p.mp4', 0)] }] } as unknown as Timeline;
  const info2 = await readFullSize(film, [gone]);
  ok('a missing file falls back to its name: 480p, nothing full size', info2.sizes?.[src('generations/S0/takes/take1/S0-take1-480p.mp4')] === '480p' && !Object.keys(info2.originals ?? {}).length, info2);

  // ---- a take in the working cut only (put in after the last save), its upscaled file on disk
  const UP = 'generations/S2/takes/take4/S2-take4-480p.mp4';
  make(UP, 480, 854);
  make(UP.replace('-480p.', '-1080p-up.'), 1080, 1920);
  make(SMALL.replace('S6', 'S7'), 480, 854);
  const vclip = (id: string, r: string, at: number) => ({ id, src: src(r), at, in: 0, out: 2 });
  const v1 = { version: 'v1', fps: 24, width: 1080, height: 1920, at: '2026-12-02T10:00:00.000Z', note: 'saved', by: 'user',
    tracks: [{ id: 'V1', kind: 'video', name: 'V1', clips: [vclip('s', SMALL.replace('S6', 'S7'), 0)] }] };
  mkdirSync(path.join(film.dir, 'cut'), { recursive: true });
  // the first fixture's version leaves no file behind: only this film's v1 is saved
  writeFileSync(path.join(film.dir, 'cut/v1.json'), JSON.stringify(v1));
  const store = diskStore(film);
  const w0 = await ensureWorking(store);
  ok('fixture: the working cut is seeded from v1', !!w0 && w0.working.version === 'v1', w0?.working);
  const added = await step(store, { rev: w0!.working.rev, words: 'put S2 take 4 in', by: 'user',
    tracks: [{ id: 'V1', kind: 'video', name: 'V1', clips: [vclip('s', SMALL.replace('S6', 'S7'), 0), vclip('u', UP, 2)] }] as unknown as Timeline['tracks'] });
  ok('fixture: the take is in the working cut, unsaved', added.working.edited && added.working.tracks[0].clips.length === 2, added.working);
  const workingFile = readFileSync(path.join(film.dir, 'cut/working.json'), 'utf8');
  const info3 = await readFullSize(film);   // what GET …/full answers
  ok('the working cut\'s take reads as upscaled (its upscaled file)', info3.upscaled?.[src(UP)] === src(UP.replace('-480p.', '-1080p-up.')), info3.upscaled);
  ok('its size is still known (480p, the badge says upscaled, not "full")', info3.sizes?.[src(UP)] === '480p' && !madeFull(info3, src(UP)), info3.sizes);
  ok('the saved take with no full-size file is still small', !info3.upscaled?.[src(SMALL.replace('S6', 'S7'))] && !info3.takes[src(SMALL.replace('S6', 'S7'))]);
  ok('the file time of the upscaled take is read (master staleness)', !!info3.times?.[src(UP.replace('-480p.', '-1080p-up.'))]);
  const wtl = { ...v1, tracks: added.working.tracks } as unknown as Timeline;
  const wp = picturePieces(wtl, info3);
  ok('the 1080p view plays the take from its upscaled file', wp.some((p) => p.clip.id === 'u' && p.kind === 'upscaled'), wp.map((p) => [p.clip.id, p.kind]));
  const wm = pictureMade(wp);
  const wshots = Object.fromEntries(wm.sources.map((x) => [x.kind, x.shots]));
  ok('"Upscale on Higgsfield" offers only the 480p shot, not the upscaled take', wp.filter((p) => p.kind === 'small').map((p) => p.clip.id).join() === 's', wp.map((p) => [p.clip.id, p.kind]));
  ok('Full size: 1 of 2 shots (1 upscaled, 1 scaled up)', wshots.upscaled === 1 && wshots.small === 1 && wm.shots === 2, wshots);
  ok('reading it wrote nothing (working.json unchanged)', readFileSync(path.join(film.dir, 'cut/working.json'), 'utf8') === workingFile);
  // a render of the saved v1 is unchanged: v1 has no such clip, and its own pieces are as before
  const v1tl = { ...v1 } as unknown as Timeline;
  const rp = picturePieces(v1tl, await readFullSize(film, [v1tl]));
  ok('a render of saved v1: its one shot still scaled up, nothing else', rp.length === 1 && rp[0].kind === 'small', rp.map((p) => [p.clip.id, p.kind]));
} finally {
  rmSync(tmp, { recursive: true, force: true });
}
}

void main().then(() => {
  console.log(`\n${n - bad}/${n} passed`);
  process.exit(bad ? 1 : 0);
});
