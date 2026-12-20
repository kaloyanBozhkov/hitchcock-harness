// npm run take-cut-recut:test
// The cut engine swap and the per-film recut (server/edit/shots.ts, server/edit/recut.ts,
// scripts/take-cut-recut.ts, components/edit/shots.ts clipTake). On a small film made in a temporary folder (ffmpeg
// draws its takes; nothing real is read or written):
//   - the switch: a take that lands is cut by the new engine; a take stored before keeps its reading and is read again
//     (when readAgain says so) by the engine that read it;
//   - the dry run prints and writes nothing; --write backs up and changes only the changed takes, never a hand-cut one;
//     --undo puts the backup back;
//   - the cut is untouched: cut/working.json and cut/v1.json byte for byte, the master's render plan the same, the
//     page's cut in shots (pieces, labels, numbers, trim limits) the same, while the Takes data shows the new pieces; a
//     clip laid after the recut uses the new pieces;
//   - the app's memory: a store written by another process (the tool) is read again at the next look.
import { execFileSync, spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, readFileSync, rmSync, statSync, writeFileSync, existsSync, readdirSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const root = mkdtempSync(path.join(os.tmpdir(), 'recut-test-'));
const repo = path.join(root, 'repo');
const slug = 'recut-test';
const dir = path.join(repo, 'assets', 'films', slug);
process.env.HARNESS_FILM_REPO = repo;
process.env.HARNESS_DIR = path.join(root, 'harness');
process.env.HARNESS_NO_CUT_WATCH = '1';
process.env.HARNESS_DRIVE_ROOT = root;
const FFMPEG = process.env.HARNESS_FFMPEG || 'ffmpeg';
const FPS = 24;

let n = 0, bad = 0;
const ok = (what: string, cond: boolean, got?: unknown): void => { n++; if (!cond) { bad++; console.log(`✗ ${what}${got === undefined ? '' : ` · ${JSON.stringify(got)}`}`); } else console.log(`ok · ${what}`); };
const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);
const rel = (scene: string, k: number) => `generations/${scene}/takes/take${k}/${scene}-take${k}-480p.mp4`;
const src = (r: string) => `assets/films/${slug}/${r}`;

/** A take of three shots, 2 s each, with hard cuts between unlike pictures. */
function take(r: string, kinds = ['testsrc', 'smptebars', 'rgbtestsrc']): void {
  const f = path.join(dir, r);
  mkdirSync(path.dirname(f), { recursive: true });
  execFileSync(FFMPEG, ['-v', 'error', '-y', ...kinds.flatMap((k) => ['-f', 'lavfi', '-i', `${k}=s=180x320:r=${FPS}:d=2`]),
    '-f', 'lavfi', '-i', `sine=frequency=440:sample_rate=48000:duration=${2 * kinds.length}`,
    '-filter_complex', `${kinds.map((_, i) => `[${i}]`).join('')}concat=n=${kinds.length}:v=1:a=0[v]`, '-map', '[v]', '-map', `${kinds.length}:a`,
    '-pix_fmt', 'yuv420p', '-c:v', 'libx264', '-preset', 'ultrafast', '-g', '1', '-c:a', 'aac', '-shortest', f]);
}

const CLI = path.join(__dirname, 'take-cut-recut.ts');
const cli = (...a: string[]) => spawnSync(process.execPath, [path.join(__dirname, '..', 'node_modules', 'tsx', 'dist', 'cli.mjs'), CLI, '--film', slug, ...a], { encoding: 'utf8', env: process.env, cwd: path.join(__dirname, '..') });

(async () => {
  try {
    const { cutFilm, validateTimeline } = await import('../src/server/edit/timeline');
    const S = await import('../src/server/edit/shots');
    const { readTakeCutsNew } = await import('../src/server/edit/cutEngine');
    const { recutPlan, recutWrite, recutUndo } = await import('../src/server/edit/recut');
    const P = await import('../src/components/edit/shots');
    const R = await import('../src/server/edit/render');
    const { pickupView } = await import('../src/components/edit/pickupRows');

    // ---- the switch, pure
    ok('readWith: a take that just landed: the new engine', S.readWith(true, undefined) === 'new' && S.readWith(true, { v: 2 }) === 'new');
    ok('readWith: a take stored by the old reading, read again: the old engine', S.readWith(false, { v: 2 }) === 'old' && S.readWith(false, {}) === 'old');
    ok('readWith: a take the new engine read, read again: the new engine', S.readWith(false, { v: S.NEW_ENGINE }) === 'new');
    const plan8 = { shots: 8, from: 'x' };
    ok('readAgain: a new-engine reading short of the same plan is not read again', !S.readAgain({ size: 1, mtime: 1, cuts: [1, 2], v: S.NEW_ENGINE, planned: 8 }, plan8));
    ok('readAgain: …for another plan it is, once', S.readAgain({ size: 1, mtime: 1, cuts: [1, 2], v: S.NEW_ENGINE, planned: 6 }, plan8));
    ok('readAgain: an old-engine reading for the same plan: as before, not again', !S.readAgain({ size: 1, mtime: 1, cuts: [1, 2], v: 2, planned: 8 }, plan8));
    ok('clipRoot: a piece and a blade half keep the root id', P.clipRoot('c9~2') === 'c9' && P.clipRoot('c9~2.3') === 'c9' && P.clipRoot('c9.lx3a') === 'c9' && P.clipRoot('c9a') === 'c9a');

    // ---- the film: S1 take 1 (in the cut), S1 take 2 (hand cuts), S2 take 1 (not in any cut)
    for (const r of [rel('S1', 1), rel('S1', 2), rel('S2', 1)]) take(r);
    writeFileSync(path.join(dir, path.dirname(rel('S1', 2)), 'cuts.json'), JSON.stringify({ cuts: [2] }));
    // S1's shots file lists two shots, 4 and 5: the take cut in two is numbered by it; cut in three, it no longer fits
    writeFileSync(path.join(dir, 'generations', 'S1', 'S1-shots.json'), JSON.stringify({ shots: [{ id: '4' }, { id: '5' }] }));
    const film = await cutFilm(slug);
    const truth = await readTakeCutsNew(path.join(dir, rel('S1', 1)), undefined, 6);
    ok('the new engine finds both cuts of the drawn take', !!truth && truth.length === 2 && Math.abs(truth[0] - 2) < 0.05 && Math.abs(truth[1] - 4) < 0.05, truth);
    // the store as the old reading left it: the cut at 4 s missed in S1 take 1 and S2 take 1
    const store: Record<string, unknown> = {};
    for (const r of [rel('S1', 1), rel('S1', 2), rel('S2', 1)]) {
      const st = statSync(path.join(dir, r));
      store[r] = { size: st.size, mtime: Math.floor(st.mtimeMs), seconds: 6, cuts: [truth![0]], v: 2 };
    }
    mkdirSync(path.join(dir, 'harness'), { recursive: true });
    const storeFile = path.join(dir, 'harness', 'shots.json');
    writeFileSync(storeFile, `${JSON.stringify(store, null, 1)}\n`);
    const storeBytes = readFileSync(storeFile);

    // the cut: S1 take 1 laid whole at normal speed (the page splits it at its shots), its sound under it
    const clip = { id: 'c1', src: src(rel('S1', 1)), in: 0, out: 6, at: 0, label: 'S1 · take 1', takeRef: { scene: 'S1', take: 'take 1' } };
    const raw = { version: 'v1', fps: FPS, width: 1080, height: 1920, at: '2026-12-14T00:00:00.000Z', by: 'user', markers: [],
      tracks: [{ id: 'V1', kind: 'video', name: 'Picture', clips: [clip] }, { id: 'A1', kind: 'audio', name: 'Dialogue', clips: [{ ...clip, id: 'c1a' }] }] };
    mkdirSync(path.join(dir, 'cut'), { recursive: true });
    writeFileSync(path.join(dir, 'cut', 'v1.json'), `${JSON.stringify(raw, null, 1)}\n`);
    writeFileSync(path.join(dir, 'cut', 'working.json'), `${JSON.stringify({ ...raw, rev: 1, version: 'v1', equals: 'v1', edited: false, note: 'start' }, null, 1)}\n`);
    const cutBytes = () => ['cut/v1.json', 'cut/working.json'].map((f) => readFileSync(path.join(dir, f)).toString('base64')).join('|');
    const cut0 = cutBytes();

    const { timeline: tl, problems } = await validateTimeline(raw, film);
    ok('the cut is valid', !!tl, problems);
    const graph = async () => {
      const s = mkdtempSync(path.join(root, 'scratch-'));
      const g = await R.buildGraph(film, tl!, 'master', path.join(s, 'out.mp4'), s);
      // picture.sourcesAt is the clock at the moment the plan read its sources (render.ts masterPlan), a new time on
      // every call: kept out of the comparison, but it must be there and be a time
      const { sourcesAt, ...picture } = g.picture ?? {};
      return JSON.stringify({ args: g.args.map((a) => a.split(s).join('<s>')), summary: g.summary, picture, read: !!sourcesAt && !Number.isNaN(Date.parse(sourcesAt)), frames: g.frames });
    };
    const page = async () => {
      const { takes } = await S.filmShots(film);
      const by = pickupView({ takes, scenes: [] }).by;
      const split = P.shotTimeline(tl!, by);
      const v = P.mainTracks(split).v!.clips;
      return { takes, by, split, look: JSON.stringify({ split, nums: v.map((c) => P.shotNo(c, by)), frames: v.map((c) => P.clipFrames(c, by, 6, FPS)) }) };
    };
    const before = await page();
    const graph0 = await graph();
    ok('before: the page cuts the laid clip at its stored cut (2 pieces, shots 4 and 5 by the shots file)', P.mainTracks(before.split).v!.clips.length === 2 && same(P.mainTracks(before.split).v!.clips.map((c) => c.label), ['S1 · take 1 · shot 4', 'S1 · take 1 · shot 5']), P.mainTracks(before.split).v!.clips.map((c) => [c.id, c.in, c.out, c.label]));

    // ---- a take that lands now: the new engine, stored as its reading
    take(rel('S3', 1));
    let done!: () => void;
    const finished = new Promise<void>((r) => { done = r; });
    const w = await S.filmShots(film, () => done());
    ok('the new take waits for its reading, the stored ones do not', w.waiting === 1, w.waiting);
    await finished;
    const after1 = JSON.parse(readFileSync(storeFile, 'utf8')) as Record<string, { cuts: number[]; v?: number }>;
    ok('the new take is cut by the new engine (v 3, both cuts)', after1[rel('S3', 1)]?.v === S.NEW_ENGINE && after1[rel('S3', 1)].cuts.length === 2, after1[rel('S3', 1)]);
    ok('the switch re-read no stored take', same(after1[rel('S1', 1)], store[rel('S1', 1)]) && same(after1[rel('S2', 1)], store[rel('S2', 1)]) && same(after1[rel('S1', 2)], store[rel('S1', 2)]));
    // the store as the film had it, before the take landed, for the byte checks below
    writeFileSync(storeFile, storeBytes);
    rmSync(path.join(dir, 'generations', 'S3'), { recursive: true });

    // ---- the dry run: what would change, nothing written
    const rows = await recutPlan(film);
    const row = (r: string) => rows.find((x) => x.rel === r)!;
    ok('dry: S1 take 1 would change, its old and new pieces', row(rel('S1', 1)).state === 'change' && row(rel('S1', 1)).next!.length === 2 && row(rel('S1', 1)).old.length === 1, row(rel('S1', 1)));
    ok('dry: its clips in the current cut are named', same(row(rel('S1', 1)).inCut.map((x) => x.id), ['c1', 'c1a']) && same(row(rel('S1', 1)).laidIds, ['c1', 'c1a']), row(rel('S1', 1)).inCut);
    ok('dry: S1 take 2 has hand cuts, left alone', row(rel('S1', 2)).state === 'hand');
    ok('dry: S2 take 1 would change, no clip of any cut plays it', row(rel('S2', 1)).state === 'change' && !row(rel('S2', 1)).inCut.length && !row(rel('S2', 1)).laidIds.length);
    const dry = cli();
    ok('dry CLI: prints the take, frames and seconds, and the summary', dry.status === 0 && /≠ S1 · take 1/.test(dry.stdout) && /2 pieces \[f 48 · s 2\.000\] → 3 pieces \[f 48, 96 · s 2\.000, 4\.000\]/.test(dry.stdout)
      && /summary: 3 stored takes \(1 with clips in the current cut, working\) · 2 would change · 0 the same · 1 hand cuts skipped/.test(dry.stdout), dry.stdout + dry.stderr);
    ok('dry: shots.json not written, no backup', readFileSync(storeFile).equals(storeBytes) && !readdirSync(path.join(dir, 'harness')).some((x) => x.includes('.bak')));

    // ---- --write, from another process, while this one (the app) holds the store in memory
    const wr = cli('--write');
    ok('write CLI: done, says the backup', wr.status === 0 && /backup: assets\/films\/recut-test\/harness\/shots\.json\.recut-.*\.bak · written: 2 takes/.test(wr.stdout), wr.stdout + wr.stderr);
    const bak = readdirSync(path.join(dir, 'harness')).filter((x) => /^shots\.json\.recut-.*\.bak$/.test(x));
    ok('write: the backup is the store as it was', bak.length === 1 && readFileSync(path.join(dir, 'harness', bak[0])).equals(storeBytes));
    const st = JSON.parse(readFileSync(storeFile, 'utf8')) as Record<string, { cuts: number[]; v?: number; laid?: { cuts: number[]; clips: string[] }[]; size: number; mtime: number; seconds?: number }>;
    ok('write: S1 take 1 has the new cuts, v 3, the reading of before kept for c1 and c1a', st[rel('S1', 1)].cuts.length === 2 && st[rel('S1', 1)].v === S.NEW_ENGINE && same(st[rel('S1', 1)].laid, [{ cuts: [truth![0]], ids: [4, 5], clips: ['c1', 'c1a'] }]), st[rel('S1', 1)]);
    ok('write: its size, time and length kept', st[rel('S1', 1)].size === (store[rel('S1', 1)] as { size: number }).size && st[rel('S1', 1)].seconds === 6);
    ok('write: the hand-cut take untouched', same(st[rel('S1', 2)], store[rel('S1', 2)]));
    ok('write: S2 take 1 recut, nothing laid', st[rel('S2', 1)].cuts.length === 2 && !st[rel('S2', 1)].laid);

    // ---- the cut is untouched
    ok('the cut files are byte for byte the same', cutBytes() === cut0);
    const after = await page();
    ok('the app read the store again (another process wrote it): the Takes data shows the new pieces', after.takes.find((t) => t.src === src(rel('S1', 1)))?.cuts?.length === 2, after.takes.find((t) => t.src === src(rel('S1', 1))));
    ok('the page\'s cut in shots is the same: pieces, labels, numbers, trim limits', after.look === before.look, { before: before.look, after: after.look });
    ok('the master\'s render plan is the same (graph, summary, what its picture is made from)', (await graph()) === graph0);
    // without the guard the laid clip would show 3 pieces: the test means something
    const bare = new Map([...after.by].map(([k, t]) => [k, { ...t, laid: undefined }]));
    ok('control: without the kept reading the page would cut the laid clip in 3, numbered 1 to 3', same(P.mainTracks(P.shotTimeline(tl!, bare)).v!.clips.map((c) => c.label), ['S1 · take 1 · shot 1', 'S1 · take 1 · shot 2', 'S1 · take 1 · shot 3']));
    // every new piece the laid clip plays whole or for at least half of it is in the film (shots.ts inFilm): all three
    ok('the Takes view rings the new pieces the laid clip plays', same([...P.inFilm(after.split, after.by)].sort(), [1, 2, 3].map((k) => `${src(rel('S1', 1))}#${k}`)), [...P.inFilm(after.split, after.by)]);
    // a shot laid after the recut: the new pieces
    const t1 = after.by.get(src(rel('S1', 1)))!;
    const put = P.putShot(after.split, 'S1', 2, t1, 'take 1', after.by, 'cnew');
    const nc = put && P.mainTracks(put.tl).v!.clips.find((c) => c.id === 'cnew');
    ok('a clip laid after the recut is the new shot 2 (2 s to 4 s), read by the new pieces', !!nc && Math.abs(nc.in - 2) < 0.05 && Math.abs(nc.out - 4) < 0.05 && P.ownShotOf(nc, after.by)?.n === 2, nc);

    // ---- recut again: nothing more to change; --undo puts the backup back
    const again = await recutPlan(film);
    ok('recut again: nothing changes', again.every((r) => r.state !== 'change'), again.map((r) => [r.rel, r.state]));
    const un = cli('--undo');
    ok('undo CLI: restores the backup', un.status === 0 && /restored assets\/films\/recut-test\/harness\/shots\.json\.recut-.*\.bak as harness\/shots\.json/.test(un.stdout), un.stdout + un.stderr);
    ok('undo: the store is byte for byte the one before', readFileSync(storeFile).equals(storeBytes));
    const back = await page();
    ok('undo: the app reads it again, the Takes data has the old pieces, the page the same', back.takes.find((t) => t.src === src(rel('S1', 1)))?.cuts?.length === 1 && back.look === before.look);
    ok('undo: a second undo has nothing left', !(await recutUndo(film)).restored);
    // write in this process too: the same entries (recutWrite on the plan)
    const w2 = await recutWrite(film, await recutPlan(film), new Date('2026-12-14T12:00:00Z'));
    ok('recutWrite in process: the same two takes', same(w2.written.sort(), [rel('S1', 1), rel('S2', 1)].sort()) && existsSync(w2.backup));
    ok('the cut files are still byte for byte the same', cutBytes() === cut0);
  } catch (e) {
    bad++; console.log(`✗ threw: ${e instanceof Error ? e.stack : e}`);
  } finally {
    rmSync(root, { recursive: true, force: true });
    console.log(`take-cut-recut: ${n - bad}/${n} checks passed`);
    process.exit(bad ? 1 : 0);
  }
})();
