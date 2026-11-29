// npx tsx scripts/state-kept-test.ts
// The film state is kept while its folder is watched, and only pushed when it changed (src/server/films/state.ts,
// watcher.ts). Checks, on temp folders (deleted after), with a stand-in for the registry and the reader:
// - with no watch a state is trusted a few seconds; built again with the same content it keeps its stamp (updatedAt),
//   so the stream sends nothing; a change told (invalidate) always gives a new stamp
// - a watch drops a state built before it; one built after is kept while it runs (past the unwatched 5 s)
// - a file written in the folder (or taste.md in the repo) makes the next read fresh, and a page listening gets it pushed
// - scratch (.nosync, .DS_Store) changes nothing
// - after its last page leaves the watch stays open a while (HARNESS_WATCH_IDLE_MS here 1.5 s) and then closes; at
//   most MAX_WATCHES stay open once the newest are past their first moments (HARNESS_WATCH_GRACE_MS, here 0.3 s)
import { mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';

process.env.HARNESS_WATCH_IDLE_MS = '1500';
process.env.HARNESS_WATCH_GRACE_MS = '300';
const root = mkdtempSync(path.join(os.tmpdir(), 'state-kept-test-'));
let checks = 0;
function check(what: string, ok: boolean, got?: unknown): void {
  checks++;
  if (!ok) { console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got).slice(0, 400)}`}`); throw new Error(`failed: ${what}`); }
  console.log(`ok · ${what}`);
}
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
async function until(fn: () => boolean, ms = 3000): Promise<boolean> {
  const end = Date.now() + ms;
  while (Date.now() < end) { if (fn()) return true; await sleep(50); }
  return fn();
}

async function main(): Promise<void> {
  const { getFilmState, invalidateFilmState, MAX_STATES, filmStateCache } = await import('../src/server/films/state');
  const { watchFilm, subscribeFilm, filmWatches, MAX_WATCHES } = await import('../src/server/films/watcher');
  type Deps = NonNullable<Parameters<typeof getFilmState>[1]>;
  type Film = Awaited<ReturnType<Deps['find']>>;

  const repo = path.join(root, 'repo');
  mkdirSync(repo);
  writeFileSync(path.join(repo, 'taste.md'), '# taste\n');
  const films = new Map<string, NonNullable<Film>>();
  function makeFilm(slug: string): string {
    const folder = path.join(repo, 'films', slug);
    mkdirSync(folder, { recursive: true });
    writeFileSync(path.join(folder, 'brief.md'), 'one');
    films.set(slug, { slug, title: slug, folder, repo } as unknown as NonNullable<Film>);
    return folder;
  }
  let builds = 0;
  const deps: Deps = {
    find: async (slug) => films.get(slug),
    build: async (film) => {
      builds++;
      const names = readdirSync(film.folder).filter((n) => !n.includes('nosync') && n !== '.DS_Store').sort();
      return { film, names, brief: readFileSync(path.join(film.folder, 'brief.md'), 'utf8'), taste: readFileSync(path.join(repo, 'taste.md'), 'utf8'), updatedAt: new Date().toISOString() } as never;
    },
  };
  const opts = { find: deps.find, state: deps };
  type S = { updatedAt: string; names: string[]; brief: string; taste: string };
  const get = async (slug: string) => (await getFilmState(slug, deps)) as unknown as S;

  // ---- no watch
  const A = 'film-a';
  const folderA = makeFilm(A);
  const s1 = await get(A);
  await get(A);
  check('a state is built once and kept a moment', builds === 1, builds);
  await sleep(5200);
  const s2 = await get(A);
  check('unwatched, it is built again after 5 s', builds === 2, builds);
  check('same content, no change told: the same stamp (the stream sends nothing)', s2.updatedAt === s1.updatedAt, [s1.updatedAt, s2.updatedAt]);
  await sleep(5);
  invalidateFilmState(A);
  const s3 = await get(A);
  check('a change told gives a new stamp, even with the same content', builds === 3 && s3.updatedAt !== s1.updatedAt, [builds, s3.updatedAt]);

  // ---- watched
  await watchFilm(A, opts);
  check('the watch is open', filmWatches.open().includes(A));
  const pushed: S[] = [];
  const un = await subscribeFilm(A, (s) => pushed.push(s as unknown as S), opts);
  check('a page subscribes', !!un);
  check('a state built before the watch is dropped', !filmStateCache.has(A));
  const s4 = await get(A);
  check('so the next read builds one', builds === 4 && s4.brief === 'one', builds);
  await sleep(5300);
  await get(A);
  check('watched, it is kept past the unwatched 5 s', builds === 4, builds);

  writeFileSync(path.join(folderA, 'brief.md'), 'two');
  check('a file written in the folder drops the kept state', await until(() => !filmStateCache.has(A)));
  const s5 = await get(A);
  check('and the next read is fresh', s5.brief === 'two' && s5.updatedAt !== s4.updatedAt, [s5.brief, builds]);
  check('the page listening got it pushed', await until(() => pushed.some((s) => s.brief === 'two')), pushed.map((s) => s.brief));

  writeFileSync(path.join(folderA, 'new-take.mp4'), 'x');
  check('a page listening gets the change pushed', await until(() => pushed.some((s) => s.names.includes('new-take.mp4'))), pushed.map((s) => s.names));
  const n = pushed.length;
  await sleep(1000);   // let any late event of that write settle
  const settled = pushed.length;
  mkdirSync(path.join(folderA, 'scratch.nosync'));
  writeFileSync(path.join(folderA, 'scratch.nosync', 'f.txt'), 'x');
  writeFileSync(path.join(folderA, '.DS_Store'), 'x');
  await sleep(1500);
  check('scratch (.nosync, .DS_Store) pushes nothing', pushed.length === settled, [n, settled, pushed.length]);
  writeFileSync(path.join(repo, 'taste.md'), '# taste\n- a pick\n');
  check('taste.md in the repo pushes too', await until(() => pushed.some((s) => s.taste.includes('a pick'))));

  // ---- idle, then closed
  un!();
  check('after the last page leaves the watch stays open', filmWatches.open().includes(A));
  const b = builds;
  await get(A);
  check('and its state stays kept', builds === b, builds);
  check('it closes after the idle time', await until(() => !filmWatches.open().includes(A), 3000));

  // ---- the cap
  for (const slug of ['c1', 'c2', 'c3', 'c4', 'c5', 'c6']) { makeFilm(slug); await watchFilm(slug, opts); await sleep(5); }
  check('watches just opened are never closed to make room (a page is about to subscribe)', filmWatches.open().length === 6, filmWatches.open());
  filmWatches.closeAll();
  for (const slug of ['c1', 'c2', 'c3', 'c4', 'c5']) { await watchFilm(slug, opts); await sleep(5); }
  await sleep(400);
  await watchFilm('c6', opts);
  check(`at most ${MAX_WATCHES} watches stay open, the longest idle closes first`, filmWatches.open().length === MAX_WATCHES && !filmWatches.open().includes('c1') && filmWatches.open().includes('c6'), filmWatches.open());
  for (const slug of ['c1', 'c2', 'c3', 'c4', 'c5', 'c6']) await get(slug);
  check(`at most ${MAX_STATES} states are kept`, filmStateCache.size() <= MAX_STATES, filmStateCache.size());
  filmWatches.closeAll();
  console.log(`state-kept-test: ${checks} checks passed`);
}

main().catch((e) => { console.error(e); process.exitCode = 1; }).finally(() => rmSync(root, { recursive: true, force: true }));
