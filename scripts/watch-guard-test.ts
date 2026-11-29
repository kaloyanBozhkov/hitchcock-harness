// npx tsx scripts/watch-guard-test.ts
// The film watcher's guards (src/server/films/watcher.ts, state.ts). On temp folders (deleted after),
// with a stand-in for the registry and the reader:
// - four films each with a page listening, then a fifth film's page: it subscribes at once, and the server keeps
//   answering (timers fire) — the fifth watch was closed as it opened and its subscription looped for ever
// - a film folder that goes away (a drive unmounted) and comes back as another folder (mounted again): the look every
//   minute (checkWatches) stops trusting the state, opens the watch again, and a change after it is pushed
// - the registry's part of the state (status, stage) changing with nothing in the folder: the look rebuilds the state
//   and pushes it to the page; a page reading a kept state after the registry changed gets the new one
// - a file written slowly (a long copy): the last push has its whole size (the write's end is an event of its own)
// - a film no watch can follow (no repo): its page still gets a change (the state built again every POLL_MS, here
//   0.3 s), and nothing while the content stays the same (it keeps its stamp)
import { mkdirSync, mkdtempSync, openSync, readdirSync, readFileSync, renameSync, rmSync, statSync, writeFileSync, writeSync, closeSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';

process.env.HARNESS_WATCH_IDLE_MS = '60000';
process.env.HARNESS_WATCH_GRACE_MS = '300';
process.env.HARNESS_WATCH_CHECK_MS = '3600000';   // the test calls checkWatches itself
process.env.HARNESS_WATCH_RETRY_MS = '400';
process.env.HARNESS_STATE_REF_MS = '200';
process.env.HARNESS_STATE_POLL_MS = '300';
process.env.HARNESS_STATE_UNWATCHED_MS = '400';
const root = mkdtempSync(path.join(os.tmpdir(), 'watch-guard-test-'));
let checks = 0;
function check(what: string, ok: boolean, got?: unknown): void {
  checks++;
  if (!ok) { console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got).slice(0, 400)}`}`); throw new Error(`failed: ${what}`); }
  console.log(`ok · ${what}`);
}
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
async function until(fn: () => boolean, ms = 4000): Promise<boolean> {
  const end = Date.now() + ms;
  while (Date.now() < end) { if (fn()) return true; await sleep(50); }
  return fn();
}

async function main(): Promise<void> {
  const { getFilmState } = await import('../src/server/films/state');
  const { subscribeFilm, followFilm, filmWatches, checkWatches, MAX_WATCHES } = await import('../src/server/films/watcher');
  type Deps = NonNullable<Parameters<typeof getFilmState>[1]>;
  type Film = NonNullable<Awaited<ReturnType<Deps['find']>>>;

  const repo = path.join(root, 'repo');
  mkdirSync(repo);
  writeFileSync(path.join(repo, 'taste.md'), '# taste\n');
  const films = new Map<string, Film>();
  function makeFilm(slug: string): string {
    const folder = path.join(repo, 'films', slug);
    mkdirSync(folder, { recursive: true });
    writeFileSync(path.join(folder, 'brief.md'), 'one');
    films.set(slug, { slug, title: slug, folder, repo, status: 'in-progress' } as unknown as Film);
    return folder;
  }
  const deps: Deps = {
    // a new object on each find, as the registry gives after its rebuild
    find: async (slug) => { const f = films.get(slug); return f ? ({ ...f } as Film) : undefined; },
    build: async (film) => {
      const names = readdirSync(film.folder).sort();
      const sizes = Object.fromEntries(names.map((n) => [n, statSync(path.join(film.folder, n)).size]));
      return { film, names, sizes, brief: readFileSync(path.join(film.folder, 'brief.md'), 'utf8'), updatedAt: new Date().toISOString() } as never;
    },
  };
  const opts = { find: deps.find, state: deps };
  type S = { updatedAt: string; names: string[]; sizes: Record<string, number>; brief: string; film: { status: string } };

  // ---- the fifth film
  const subs: (() => void)[] = [];
  for (const slug of ['a', 'b', 'c', 'd']) { makeFilm(slug); const un = await subscribeFilm(slug, () => undefined, opts); if (un) subs.push(un); }
  check(`${MAX_WATCHES} films, each with a page`, subs.length === 4 && filmWatches.open().length === 4, filmWatches.open());
  makeFilm('e');
  let ticked = false;
  const tick = setTimeout(() => { ticked = true; }, 30);
  const un5 = await Promise.race([subscribeFilm('e', () => undefined, opts), sleep(2000).then(() => 'timeout' as const)]);
  check('a fifth film\'s page subscribes at once', typeof un5 === 'function', un5);
  await sleep(60);
  check('…and the server keeps answering (a timer fired)', ticked);
  clearTimeout(tick);
  check('every film with a page keeps its watch (more than the cap while pages need them)', ['a', 'b', 'c', 'd', 'e'].every((s) => filmWatches.open().includes(s)), filmWatches.open());
  for (const un of subs) un();
  (un5 as () => void)();
  filmWatches.closeAll();

  // ---- the drive goes away and comes back
  const F = 'film-f';
  const folder = makeFilm(F);
  const pushed: S[] = [];
  const un = await subscribeFilm(F, (s) => pushed.push(s as unknown as S), opts);
  check('a page follows film-f', !!un);
  const s1 = (await getFilmState(F, deps)) as unknown as S;
  renameSync(folder, `${folder}-away`);
  await checkWatches();
  check('folder gone: the look stops trusting the state (the next read builds again)', (await getFilmState(F, deps).catch(() => undefined)) !== (s1 as unknown), 'same state object');
  // mounted again: another folder at the same place (another inode)
  mkdirSync(folder);
  writeFileSync(path.join(folder, 'brief.md'), 'back');
  check('folder back: the watch opens again and pushes the state', await until(() => pushed.some((s) => s.brief === 'back')), pushed.map((s) => s.brief));
  writeFileSync(path.join(folder, 'after.txt'), 'x');
  check('a change after the remount is pushed', await until(() => pushed.some((s) => s.names.includes('after.txt'))), pushed.map((s) => s.names));
  rmSync(`${folder}-away`, { recursive: true, force: true });

  // a folder replaced with no event seen (the watch on the old one says nothing): the look sees another inode
  const before = filmWatches.open().includes(F);
  const tmp = `${folder}-new`;
  mkdirSync(tmp);
  writeFileSync(path.join(tmp, 'brief.md'), 'replaced');
  rmSync(folder, { recursive: true, force: true });
  renameSync(tmp, folder);
  await checkWatches();
  check('folder replaced: the look opens the watch again and the page gets the new state', before && await until(() => pushed.some((s) => s.brief === 'replaced')), pushed.map((s) => s.brief));

  // ---- the registry's part changes, nothing in the folder does
  await sleep(300);
  await getFilmState(F, deps);
  const n = pushed.length;
  films.get(F)!.status = 'delivered' as never;
  await sleep(250);
  await checkWatches();
  check('registry changed (delivered): the look pushes the rebuilt state', await until(() => pushed.length > n && pushed[pushed.length - 1].film.status === 'delivered'), pushed.map((s) => s.film.status));
  films.get(F)!.status = 'in-progress' as never;
  await sleep(250);
  const m = pushed.length;
  const t0 = Date.now();
  await getFilmState(F, deps);
  check('a read of a kept state is not held up by the look at the registry', Date.now() - t0 < 50, Date.now() - t0);
  check('…which, the registry changed, pushes the rebuilt state to the page', await until(() => pushed.length > m && pushed[pushed.length - 1].film.status === 'in-progress'), pushed.map((s) => s.film.status));
  const s2 = (await getFilmState(F, deps)) as unknown as S;
  check('…and the next read gets it', s2.film.status === 'in-progress', s2.film.status);
  const k = pushed.length;
  await sleep(250);
  await checkWatches();
  await sleep(700);
  check('the registry unchanged: the look pushes nothing', pushed.length === k, [k, pushed.length]);

  // ---- a long copy
  const fd = openSync(path.join(folder, 'take.mp4'), 'w');
  const chunk = Buffer.alloc(256 * 1024, 1);
  for (let i = 0; i < 12; i++) { writeSync(fd, chunk); await sleep(120); }
  closeSync(fd);
  const whole = 12 * chunk.length;
  check('a file written slowly: the last push has its whole size', await until(() => pushed.length > 0 && pushed[pushed.length - 1].sizes['take.mp4'] === whole, 4000), pushed.map((s) => s.sizes['take.mp4']));

  un!();
  filmWatches.closeAll();

  // ---- a film with no repo: no watch, the state is built again for the page
  const N = 'no-repo';
  const nfolder = makeFilm(N);
  films.get(N)!.repo = '' as never;
  const first = (await getFilmState(N, deps)) as unknown as S;
  const got: S[] = [];
  const stopN = await followFilm(N, (s) => got.push(s as unknown as S), opts, first.updatedAt);
  check('no repo: no watch opens', !filmWatches.open().includes(N), filmWatches.open());
  await sleep(1000);
  check('…the content unchanged: nothing is handed on (it keeps its stamp)', got.length === 0, got.map((s) => s.updatedAt));
  writeFileSync(path.join(nfolder, 'brief.md'), 'changed');
  check('…a change on disk reaches the page', await until(() => got.some((s) => s.brief === 'changed'), 3000), got.map((s) => s.brief));
  const g1 = got.length;
  await sleep(1000);
  check('…once', got.length === g1, got.length);
  stopN();
  writeFileSync(path.join(nfolder, 'brief.md'), 'after stop');
  await sleep(800);
  check('…and nothing after the page left', got.length === g1, got.map((s) => s.brief));

  console.log(`watch-guard-test: ${checks} checks passed`);
}

main().catch((e) => { console.error(e); process.exitCode = 1; }).finally(() => { rmSync(root, { recursive: true, force: true }); setTimeout(() => process.exit(), 50); });
