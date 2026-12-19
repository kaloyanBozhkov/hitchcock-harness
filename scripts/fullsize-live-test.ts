// npm run fullsize-live:test
// A full-size file that lands while the Edit page is open: taken only once complete, and by itself.
// - the "complete" rule (components/edit/fullsize.ts rested): not empty and not written to for SETTLE_MS;
// - which names are full-size pictures (the watcher looks again once one has rested);
// - the player's rule for taking new pieces while playing (changedClips, takeFullNow);
// - an MP4 written to its end (server/edit/fullsize.ts mp4Whole): its boxes reach the file's end and its index is in;
//   an encoder's first bytes (no index yet) and a download cut short are not;
// - GET …/full's reader (readFullSize) on a temp film: a take's 1080p file still being written is not listed, the
//   same file rested and whole is, an empty one never, an encoder's header however old never, an upscaled cut the same;
// - the folder watcher (server/films/watcher.ts) on a temp folder, with a stand-in reader: a file written in place over
//   a second gives a push once it has rested, with nothing else touching the folder.
// Temp folders only, deleted after.
import { closeSync, mkdirSync, mkdtempSync, openSync, rmSync, statSync, utimesSync, writeFileSync, writeSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';

process.env.HARNESS_WATCH_IDLE_MS = '60000';
process.env.HARNESS_WATCH_GRACE_MS = '300';
process.env.HARNESS_WATCH_CHECK_MS = '3600000';
const root = mkdtempSync(path.join(os.tmpdir(), 'fullsize-live-test-'));
let bad = 0, n = 0;
const ok = (name: string, cond: boolean, got?: unknown): void => { n++; if (!cond) { bad++; console.error(`✗ ${name}${got === undefined ? '' : `: ${JSON.stringify(got).slice(0, 300)}`}`); } };
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

async function main(): Promise<void> {
  const { rested, SETTLE_MS, FULL_PICTURE_RE, changedClips, takeFullNow, picturePieces } = await import('../src/components/edit/fullsize');
  type Info = Parameters<typeof picturePieces>[1] & object;
  type Tl = Parameters<typeof picturePieces>[0];

  // ---- the "complete" rule
  const now = 1_000_000;
  ok('a file rested past SETTLE_MS: complete', rested({ size: 5_000_000, mtimeMs: now - SETTLE_MS - 1 }, now));
  ok('exactly SETTLE_MS: complete', rested({ size: 10, mtimeMs: now - SETTLE_MS }, now));
  ok('written to a moment ago: not yet', !rested({ size: 5_000_000, mtimeMs: now - 200 }, now));
  ok('an empty file, however old: never', !rested({ size: 0, mtimeMs: now - 60_000 }, now));
  ok('no file: no', !rested(undefined, now));
  ok('a time in the future (a clock moved): not yet', !rested({ size: 10, mtimeMs: now + 5000 }, now));

  // ---- the names the watcher looks at again
  const names = [
    'generations/FIX-S5-window/takes/take1/FIX-S5-window-take1-1080p.mp4', 'blocks/S3/takes/S3-take2-1080p-up.mp4',
    'video/1080/cut-v41-1080.mp4', 'title/title-card-1080x1920.mp4',
  ];
  for (const x of names) ok(`a full-size picture: ${x}`, FULL_PICTURE_RE.test(x));
  for (const x of ['generations/S1/takes/take1/S1-take1-480p.mp4', 'cut/renders/v41-master.mp4', 'video/1080/segments/seg-001.mp4', 'generations/S1/takes/take1/S1-take1-1080p.mp4.tmp', 'cut/v41.json'])
    ok(`not one: ${x}`, !FULL_PICTURE_RE.test(x));

  // ---- the player's rule while playing
  const A = 'assets/films/f/generations/S1/takes/take1/S1-take1-480p.mp4', B = 'assets/films/f/generations/S2/takes/take1/S2-take1-480p.mp4';
  const tl = { version: 'v1', fps: 24, width: 1080, height: 1920, tracks: [{ id: 'V1', kind: 'video', name: 'Picture', clips: [
    { id: 'c1', src: A, in: 0, out: 5, at: 0, label: 'S1' }, { id: 'c2', src: B, in: 1, out: 4, at: 5, label: 'S2' },
  ] }] } as unknown as Tl;
  const before: Info = { bases: [], takes: {}, label: 'upscaled' };
  const after: Info = { bases: [], takes: { [B]: B.replace('-480p.', '-1080p.') }, label: 'upscaled' };
  const pa = picturePieces(tl, before), pb = picturePieces(tl, after);
  const ch = changedClips(pa, pb);
  ok('S2\'s file landed: only its clip changes', ch.size === 1 && ch.has('c2'), [...ch]);
  ok('the landed piece plays from frame 0 of its own place, at the clip\'s in', pb[1].src.endsWith('S2-take1-1080p.mp4') && pb[1].t0 === 1 && pb[1].from === 120 && pb[1].kind === 'take', pb[1]);
  ok('the same info again: nothing changes', changedClips(pa, picturePieces(tl, { ...before, times: { x: 'y' } })).size === 0);
  ok('paused: taken at once', takeFullNow(false, 'c2', ch));
  ok('playing on another clip: taken at once', takeFullNow(true, 'c1', ch));
  ok('playing on the clip that changes: waits', !takeFullNow(true, 'c2', ch));
  ok('playing in a gap: taken', takeFullNow(true, undefined, ch));

  // ---- an MP4 written to its end
  const { readFullSize, mp4Whole } = await import('../src/server/edit/fullsize');
  const box = (type: string, body: number | Buffer, len?: number) => {
    const b = typeof body === 'number' ? Buffer.alloc(body, 7) : body;
    const h = Buffer.alloc(8);
    h.writeUInt32BE(len ?? b.length + 8, 0);
    h.write(type, 4, 'latin1');
    return Buffer.concat([h, b]);
  };
  const ftyp = box('ftyp', 24);
  const WHOLE = Buffer.concat([ftyp, box('free', 0), box('mdat', 4000), box('moov', 300)]);
  const FASTSTART = Buffer.concat([ftyp, box('moov', 300), box('mdat', 4000)]);
  const ENCODER_HEAD = Buffer.concat([ftyp, box('free', 0), box('mdat', 0, 0)]);           // mdat "to the end", no index yet
  const ENCODER_MID = Buffer.concat([ftyp, box('free', 0), box('mdat', 2000, 0)]);
  const DOWNLOAD = FASTSTART.subarray(0, 1200);                                              // a faststart file, cut short
  const big = Buffer.alloc(16); big.writeUInt32BE(1, 0); big.write('mdat', 4, 'latin1'); big.writeBigUInt64BE(BigInt(16 + 500), 8);
  const LARGE = Buffer.concat([ftyp, box('moov', 100), big, Buffer.alloc(500, 1)]);          // a 64-bit mdat size
  const mdir = path.join(root, 'mp4');
  mkdirSync(mdir);
  const whole = async (name: string, b: Buffer) => { const f = path.join(mdir, name); writeFileSync(f, b); return mp4Whole(f, b.length); };
  ok('an MP4 with its index at the end: whole', await whole('a.mp4', WHOLE));
  ok('a faststart MP4 (the index first): whole', await whole('b.mp4', FASTSTART));
  ok('a 64-bit box size: whole', await whole('c.mp4', LARGE));
  ok('an encoder\'s first 48 bytes (no index, mdat to the end): not whole', ENCODER_HEAD.length === 48 && !(await whole('d.mp4', ENCODER_HEAD)));
  ok('an encoder midway: not whole', !(await whole('e.mp4', ENCODER_MID)));
  ok('a download cut short (the last box runs past the bytes): not whole', !(await whole('f.mp4', DOWNLOAD)));
  ok('no index anywhere: not whole', !(await whole('g.mp4', Buffer.concat([ftyp, box('mdat', 100)]))));
  ok('a few bytes: not whole', !(await whole('h.mp4', Buffer.from('half a file'))));
  ok('no file: not whole', !(await mp4Whole(path.join(mdir, 'none.mp4'), 100)));

  // ---- GET …/full's reader on a temp film
  const repo = path.join(root, 'repo'), dir = path.join(repo, 'assets/films/f');
  const take = path.join(dir, 'generations/S1/takes/take1');
  mkdirSync(take, { recursive: true });
  mkdirSync(path.join(dir, 'cut'), { recursive: true });
  mkdirSync(path.join(dir, 'video/1080'), { recursive: true });
  writeFileSync(path.join(take, 'S1-take1-480p.mp4'), 'not a real video');
  writeFileSync(path.join(dir, 'cut/v1.json'), JSON.stringify({ ...tl, tracks: [{ ...(tl.tracks[0]), clips: [tl.tracks[0].clips[0]] }], note: 't', by: 't', at: '2026-12-15T10:00:00.000Z', markers: [] }));
  const film = { slug: 'f', repo, dir, title: 'f', show: (p: string) => path.relative(repo, p) } as unknown as Parameters<typeof readFullSize>[0];
  const hi = path.join(take, 'S1-take1-1080p.mp4');
  const old = (p: string) => { const t = (Date.now() - SETTLE_MS - 2000) / 1000; utimesSync(p, t, t); };
  let info = await readFullSize(film);
  ok('no full-size file: none listed', Object.keys(info.takes).length === 0, info.takes);
  writeFileSync(hi, ENCODER_HEAD);
  info = await readFullSize(film);
  ok('a 1080p file being written (just touched): not listed', Object.keys(info.takes).length === 0, info.takes);
  old(hi);
  info = await readFullSize(film);
  ok('an encoder\'s header left alone a while (the encoder still busy): not listed', Object.keys(info.takes).length === 0, info.takes);
  writeFileSync(hi, WHOLE);
  info = await readFullSize(film);
  ok('written to its end a moment ago: not yet', Object.keys(info.takes).length === 0, info.takes);
  ok('…and not in the times either (a master is not out of date for it)', !Object.keys(info.times ?? {}).some((k) => k.includes('1080p')), info.times);
  old(hi);
  info = await readFullSize(film);
  ok('the same file rested: listed for its take', info.takes[A] === 'assets/films/f/generations/S1/takes/take1/S1-take1-1080p.mp4', info.takes);
  ok('…with its time', !!info.times?.['assets/films/f/generations/S1/takes/take1/S1-take1-1080p.mp4']);
  writeFileSync(hi, '');
  old(hi);
  info = await readFullSize(film);
  ok('an empty 1080p file, however old: not listed', Object.keys(info.takes).length === 0, info.takes);
  rmSync(hi);
  const sv = path.join(take, 'S1-take1-1080p-up.mp4');
  writeFileSync(sv, FASTSTART);
  info = await readFullSize(film);
  ok('an upscaled file being written: not listed', Object.keys(info.upscaled ?? {}).length === 0, info.upscaled);
  old(sv);
  info = await readFullSize(film);
  ok('rested: listed', !!info.upscaled?.[A], info.upscaled);
  const base = path.join(dir, 'video/1080/cut-v1-1080.mp4');
  writeFileSync(base, WHOLE);
  info = await readFullSize(film);
  ok('an upscaled cut being written: no base yet', info.bases.length === 0, info.bases);
  old(base);
  info = await readFullSize(film);
  ok('rested: the base of v1', info.bases.length === 1 && info.bases[0].version === 'v1', info.bases);

  // ---- the watcher: a file written in place lands by itself once it has rested
  const { subscribeFilm, filmWatches, SETTLE_LOOK_MS, settles, counts } = await import('../src/server/films/watcher');
  type Deps = NonNullable<Parameters<typeof import('../src/server/films/state').getFilmState>[1]>;
  type FilmRef = NonNullable<Awaited<ReturnType<Deps['find']>>>;
  ok('the watcher looks again after SETTLE_MS', SETTLE_LOOK_MS > SETTLE_MS);
  ok('a take\'s 1080p name counts and settles', settles('generations/S1/takes/take1/S1-take1-1080p.mp4') && counts(dir, 'generations/S1/takes/take1/S1-take1-1080p.mp4'));
  const wfolder = path.join(root, 'wrepo/assets/films/w');
  const wtake = path.join(wfolder, 'generations/S1/takes/take1');
  mkdirSync(wtake, { recursive: true });
  writeFileSync(path.join(root, 'wrepo/taste.md'), '# taste\n');
  const ref = { slug: 'w', title: 'w', folder: wfolder, repo: path.join(root, 'wrepo'), status: 'in-progress' } as unknown as FilmRef;
  const file = path.join(wtake, 'S1-take1-1080p.mp4');
  // the stand-in reader: what GET …/full would say of the file at the time of the build
  const deps: Deps = {
    find: async () => ({ ...ref }) as FilmRef,
    build: async () => {
      let st: { size: number; mtimeMs: number } | undefined;
      try { st = statSync(file); } catch { st = undefined; }
      return { updatedAt: new Date().toISOString(), landed: rested(st, Date.now()), size: st?.size ?? -1 } as never;
    },
  };
  const pushes: { at: number; landed: boolean; size: number }[] = [];
  const un = await subscribeFilm('w', (s) => { const x = s as unknown as { landed: boolean; size: number }; pushes.push({ at: Date.now(), landed: x.landed, size: x.size }); }, { find: deps.find, state: deps });
  ok('the temp film is watched', !!un);
  await sleep(300);
  // written in place, in pieces over about a second (as a download or an encoder does), then closed
  const fd = openSync(file, 'w');
  for (let i = 0; i < 5; i++) { writeSync(fd, Buffer.alloc(64 * 1024, i)); await sleep(220); }
  closeSync(fd);
  const closedAt = Date.now();
  const end = closedAt + SETTLE_LOOK_MS + 2500;
  while (Date.now() < end && !pushes.some((p) => p.landed)) await sleep(50);
  const land = pushes.find((p) => p.landed);
  ok('a push says the file landed, with nothing else touching the folder', !!land, pushes);
  ok('…with its whole size', land?.size === 5 * 64 * 1024, land);
  ok('…within a few seconds of the close', !!land && land.at - closedAt < SETTLE_LOOK_MS + 1500, land && land.at - closedAt);
  ok('no push before it said it landed while it was being written', pushes.filter((p) => p.landed && p.at < closedAt).length === 0, pushes);
  const count = pushes.length;
  await sleep(SETTLE_LOOK_MS + 800);
  ok('then quiet: no more looks with nothing changing (nothing on an interval)', pushes.length === count, pushes.length - count);
  un?.();
  filmWatches.closeAll();
}

main()
  .catch((e) => { bad++; console.error(e); })
  .finally(() => {
    rmSync(root, { recursive: true, force: true });
    console.log(bad ? `fullsize-live: ${bad} of ${n} checks failed` : `fullsize-live: all ${n} checks passed`);
    process.exit(bad ? 1 : 0);
  });
