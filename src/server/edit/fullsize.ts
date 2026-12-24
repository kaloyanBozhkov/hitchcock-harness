// The full-size pictures on disk for the Edit page's 1080p view (13 Nov 2026, ASKS 37). Served by
// GET /api/films/<film>/full as FullInfo (src/components/edit/fullsize.ts says how the player uses them). Read-only.
//
// This is a naming convention, written for Alma in recipes/edit.md ("Full-size pictures"):
//   - the full-size picture of a whole version of the cut, frame-aligned with it, is `video/1080/cut-v<n>-1080.mp4`
//     (the cheap upscale of that version's render, on Higgsfield). The app's own master render
//     `cut/renders/v<n>-master.mp4` is NOT one: it is made from these pictures (or, where there is none, from the 480p
//     scaled up), so showing it as the full-size picture called a plain scale-up "Higgsfield" (14 Nov 2026);
//   - a take's own full-size files sit beside its 480p file: `…-480p.mp4` → `…-1080p.mp4` (the take redone in Seedance)
//     and `…-1080p-up.mp4` (the whole take upscaled on Higgsfield, so later trims stay covered);
//   - the name is only a hint: a `…-480p.mp4` whose real picture is already at the cut's size (a take made at
//     1920x1080) is its own original, and `sizes` says each take's real size class;
//   - a made piece (a title card) has its full-size original beside it: `…-480x854.mp4` → `…-1080x1920.mp4` (the cut's
//     size); a picture file that is already at the cut's size is its own original (14 Nov).
// The master render reads the same (render.ts, through picturePieces).
// `blender` names the clips whose take Blender rendered (server/films/read/blenderTakes.ts): the pages offer no paid
// full-size job for those. The key is absent when the cut has none.
// The takes looked at are those of the working cut (cut/working.json, the unsaved edits the Edit page shows) as well as
// the saved versions' (a take put in after the last save and already upscaled once read as 480p, and the page offered
// to upscale it again).
// The cheap pass is called "Higgsfield" when the film's folder shows an upscale run (video/1080/upscale/ or
// video/1080/segments/segments.json), else "upscaled".
// A full-size file is listed only once it is complete: not empty, not written to for SETTLE_MS
// (components/edit/fullsize.ts rested), and, for an MP4 or MOV, whole (mp4Whole: its boxes end where the file ends and
// its index, the moov, is in; an encoder writes a few bytes, then nothing until it ends, so time alone is not enough).
// One still being written is left out; the folder watcher reads the film again once it has rested
// (server/films/watcher.ts), and the open pages then take it.
import { promises as fs } from 'node:fs';
import path from 'node:path';
import type { Timeline } from '../types';
import { atCutSize, resClass, SETTLE_MS, type FullBase, type FullInfo, type ResClass } from '@/components/edit/fullsize';
import { probe } from './probe';
import { fileComplete as complete } from './complete';
import type { FilmTarget } from '../actions/film';
import { readVersion, readVersions, resolveSrc } from './timeline';
import { diskStore, peekWorking } from './working';
import { blenderTakes } from '../films/read/blenderTakes';
import { takeFile } from '@/components/edit/shots';

const exists = (p: string) => fs.access(p).then(() => true, () => false);

// the "complete" rule lives in ./complete (the scenes reader asks it too, of a take's full-size file;)
export { mp4Whole } from './complete';
const names = (p: string) => fs.readdir(p).catch(() => [] as string[]);

/** How long until every full-size file a timeline's clips could use (a take's "…-1080p" and "…-1080p-up" beside
 *  its "…-480p", a card's "…-<W>x<H>" original, an upscaled cut video/1080/cut-v<n>-1080.mp4) has rested SETTLE_MS
 *  since its last write, in ms; 0 when none was written that recently. A file written (or touched) a moment ago reads
 *  as not there yet (readFullSize), so a master asked again right then would be judged against the file before it
 *  (a marker written right after a take's 1080p was touched once did nothing at the first ask). One stat a file. */
export async function settlingMs(film: FilmTarget, t: Pick<Timeline, 'tracks' | 'width' | 'height'>): Promise<number> {
  const W = t.width ?? 1080, H = t.height ?? 1920;
  const cands = new Set<string>();
  for (const tr of t.tracks) if (tr.kind === 'video') for (const c of tr.clips) {
    const src = c.src;
    if (!src) continue;
    if (/-480p\.[a-z0-9]+$/i.test(src)) {
      cands.add(src.replace(/-480p\.([a-z0-9]+)$/i, '-1080p.$1'));
      cands.add(src.replace(/-480p\.([a-z0-9]+)$/i, '-1080p-up.$1'));
    }
    const sized = /-(\d+)x(\d+)(\.[a-z0-9]+)$/i.exec(src);
    if (sized) cands.add(src.slice(0, sized.index) + `-${W}x${H}${sized[3]}`);
  }
  const abs = [...cands].map((s) => resolveSrc(film, s)).filter((p): p is string => !!p);
  for (const n of await names(path.join(film.dir, 'video/1080'))) if (/^cut-v\d+-1080\.mp4$/.test(n)) abs.push(path.join(film.dir, 'video/1080', n));
  const now = Date.now();
  let wait = 0;
  for (const p of abs) {
    const st = await fs.stat(p).catch(() => undefined);
    if (st && st.size > 0) wait = Math.max(wait, SETTLE_MS - (now - st.mtimeMs));
  }
  return Math.min(SETTLE_MS, Math.max(0, Math.ceil(wait)));   // a file dated ahead of the clock waits once, no longer
}

/** `also`: timelines whose clips need their files too (a render of a version that is not the current one). The
 *  current version, the working cut and every base's version are always read. */
export async function readFullSize(film: FilmTarget, also: Timeline[] = []): Promise<FullInfo> {
  const rel = (p: string) => path.relative(film.repo, path.join(film.dir, p)).split(path.sep).join('/');
  const seed = (await exists(path.join(film.dir, 'video/1080/upscale'))) || (await exists(path.join(film.dir, 'video/1080/segments/segments.json')));
  const label = seed ? 'Higgsfield' : 'upscaled';
  const now = Date.now();
  const done = (abs: string) => complete(abs, now);
  const bases: FullBase[] = [];
  for (const n of await names(path.join(film.dir, 'video/1080'))) {
    const m = /^cut-(v\d+)-1080\.mp4$/.exec(n);
    if (m && await done(path.join(film.dir, 'video/1080', n))) bases.push({ version: m[1], path: rel(`video/1080/${n}`), frames: (await probe(path.join(film.dir, 'video/1080', n)))?.video?.frames, label });
  }
  // each take's own full-size file, for the clips of the current version and of every base's version
  const tls: Pick<Timeline, 'tracks' | 'width' | 'height'>[] = [...also];
  const { current } = await readVersions(film).catch(() => ({ current: undefined }));
  if (current) tls.push(current);
  // the working cut, read only (nothing seeded or repaired): a take put in since the last save counts as well
  const working = (await peekWorking(diskStore(film)).catch(() => undefined))?.working;
  if (working && Array.isArray(working.tracks)) tls.push(working);
  for (const b of bases) { const t = await readVersion(film, b.version).catch(() => undefined); if (t) tls.push(t); }
  const takes: Record<string, string> = {};
  const upscaled: Record<string, string> = {};
  const originals: Record<string, string> = {};
  const W = tls[0]?.width ?? 1080, H = tls[0]?.height ?? 1920;
  // a full-size file beside a clip's own: there and complete (never one still being written)
  const on = (src: string) => { const p = resolveSrc(film, src); return p ? done(p) : Promise.resolve(false); };
  const clips = tls.flatMap((t) => t.tracks.filter((x) => x.kind === 'video').flatMap((x) => x.clips.filter((c) => c.src)));
  const srcs = new Set(clips.map((c) => c.src!));
  const sizes: Record<string, ResClass> = {};
  for (const src of srcs) {
    if (/-480p\.[a-z0-9]+$/i.test(src)) {
      // the name says 480p; the file's real picture decides (a take made at 1920x1080 can land as
      // "…-480p.mp4"). The probe is cached by path and mtime (probe.ts); without one, the name is the hint
      const abs = resolveSrc(film, src);
      const size = resClass((abs ? await probe(abs) : undefined)?.video, src);
      if (size) sizes[src] = size;
      const hi = src.replace(/-480p\.([a-z0-9]+)$/i, '-1080p.$1');
      if (await on(hi)) takes[src] = hi;   // a full-size copy beside it wins, as before: one take, counted once
      else if (atCutSize(size, { width: W, height: H })) { originals[src] = src; continue; }   // full size itself
      const sv = src.replace(/-480p\.([a-z0-9]+)$/i, '-1080p-up.$1');
      if (await on(sv)) upscaled[src] = sv;
      continue;
    }
    // a made piece (a title card): "…-480x854.mp4" beside "…-1080x1920.mp4", or a file already at the cut's size
    const sized = /-(\d+)x(\d+)(\.[a-z0-9]+)$/i.exec(src);
    if (sized && Number(sized[1]) < W && Number(sized[2]) < H) {
      const big = src.slice(0, sized.index) + `-${W}x${H}${sized[3]}`;
      if (await on(big)) originals[src] = big;
      continue;
    }
    const abs = resolveSrc(film, src);
    const v = abs ? (await probe(abs))?.video : undefined;
    if (v && v.width >= W && v.height >= H) originals[src] = src;
  }
  // each file's time (a stat, no reading): a master older than a file it would use now is out of date (masters.ts)
  const times: Record<string, string> = {};
  const paths = new Set([...bases.map((b) => b.path), ...Object.values(takes), ...Object.values(upscaled), ...Object.values(originals)]);
  for (const p of paths) {
    const a = resolveSrc(film, p);
    const st = a ? await fs.stat(a).catch(() => undefined) : undefined;
    if (st) times[p] = st.mtime.toISOString();
  }
  // a processed copy of a take is that take's (takeFile)
  const rendered = await blenderTakes(film, clips.map((c) => takeFile(c)!));
  const blender = [...new Set(clips.filter((c) => rendered.has(takeFile(c)!)).map((c) => c.src!))];
  return { bases, takes, upscaled, originals, label, times, sizes, ...(blender.length ? { blender } : {}) };
}
