// npx tsx scripts/posts-test.ts
// The app's side of the posts (src/server/library/posts.ts, src/lib/post.ts, /api/posts) on a temp library, with the studio's own post.py: what the app
// reads and the tool reads alike (studio/tools/blender/fixtures/post-cases.json); changed by a page's click only, in the tool's own words when it
// refuses, and never over a newer text; a missing file, a broken post and a universe that is gone take only themselves away; the video comes in parts;
// without a post the menu is as it was; what Alma is told of the page; and how a file gets to the phone (src/components/posts/save.ts), with a browser
// made up here. The temp folder is deleted after.
import assert from 'node:assert/strict';
import { AsyncLocalStorage } from 'node:async_hooks';
import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, rmSync, symlinkSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import type { Post, PostList } from '../src/lib/post';

// Next's server sets this before any of its modules load; the routes below run in a stand-in request scope
(globalThis as { AsyncLocalStorage?: unknown }).AsyncLocalStorage = AsyncLocalStorage;

const root = realpathSync(mkdtempSync(path.join(os.tmpdir(), 'hh-posts-')));
const STUDIO = path.resolve('studio');
const library = path.join(root, 'assets', 'library');
const put = (file: string, data: unknown = 'x'): string => { mkdirSync(path.dirname(file), { recursive: true }); writeFileSync(file, typeof data === 'string' || Buffer.isBuffer(data) ? data : JSON.stringify(data)); return file; };
mkdirSync(library, { recursive: true });
Object.assign(process.env, { HARNESS_FILM_REPO: STUDIO, HARNESS_DRIVE_ROOT: path.join(root, 'assets'), HARNESS_LIBRARY: library, HARNESS_DIR: path.join(root, 'harness'), HARNESS_ALMA_DRYRUN: '1', HARNESS_NO_CUT_WATCH: '1', PYTHONDONTWRITEBYTECODE: '1' });
for (const k of ['MOCK', 'HARNESS_AGENT']) delete process.env[k];

let n = 0;
const ok = async (what: string, f: () => Promise<void> | void): Promise<void> => { await f(); n++; console.log(`ok · ${what}`); };
const at = (...p: string[]): string => path.join(library, 'posts', ...p);
const file = (id: string): string => at(id, 'post.json');
const TEXT = 'One bun. Two bakers.\n\nWho gets it?';
const MP4 = Buffer.concat([Buffer.from('00000020', 'hex'), Buffer.from('ftypisom'), Buffer.alloc(5000, 7)]);
const PNG = Buffer.concat([Buffer.from('89504e470d0a1a0a', 'hex'), Buffer.alloc(40)]);
interface Answer { status: number; body: Partial<PostList> & { post?: Post; error?: string } }

async function main(): Promise<void> {
  const { pythonBin } = await import('../src/server/config');
  const lib = await import('../src/lib/post');
  const { readPosts } = await import('../src/server/library/posts');
  const { workAsyncStorage } = await import('next/dist/server/app-render/work-async-storage.external');
  const all = await import('../src/app/api/posts/route');
  const each = await import('../src/app/api/posts/[id]/route');
  const media = await import('../src/app/api/media/route');
  const scoped = <T>(fn: () => T): T => workAsyncStorage.run({ route: '/api/posts', forceStatic: true } as never, fn) as T;

  const PAGE = { host: 'localhost:8800', origin: 'http://localhost:8800', 'sec-fetch-site': 'same-origin', 'sec-fetch-mode': 'cors' };
  const answer = async (r: Response): Promise<Answer> => ({ status: r.status, body: (await r.json()) as Answer['body'] });
  const get = async () => (await answer(await scoped(() => all.GET()))).body as PostList;
  const change = async (id: string, body: unknown, headers: Record<string, string> = PAGE) => answer(await scoped(() => each.PUT(new Request('http://localhost:8800/api/posts/x', { method: 'PUT', headers, body: typeof body === 'string' ? body : JSON.stringify(body) }), { params: Promise.resolve({ id }) } as never)));
  const py = (...args: string[]): string => { const r = spawnSync(pythonBin(), [path.join(STUDIO, 'tools', 'blender', 'post.py'), ...args], { cwd: STUDIO, encoding: 'utf8', env: process.env }); assert.equal(r.status, 0, r.stderr); return r.stdout.trim(); };
  const video = put(path.join(root, 'v.mp4'), MP4);
  const cover = put(path.join(root, 'c.png'), PNG);
  const make = (id: string, ...more: string[]) => py('new', id, '--title', id.replaceAll('-', ' '), '--video', video, '--cover', cover, '--caption', TEXT, '--tags', 'baking smallshop cartoon', ...more);

  await ok('what the tool answers too: which file can be read, how a caption is kept, the copied text, the order', async () => {
    interface Case { what: string; with?: Record<string, unknown>; text?: string; hex?: string; ok: boolean }
    const cases = JSON.parse(readFileSync(path.join(STUDIO, 'tools', 'blender', 'fixtures', 'post-cases.json'), 'utf8')) as { least: Record<string, unknown>; files: Case[]; captions: { raw: string; kept: string }[]; texts: { caption: string; tags: string[]; text: string }[]; orders: { posts: { id: string; created: string; posted?: string }[]; ids: string[] }[] };
    for (const c of cases.files) {
      put(file('x'), c.hex ? Buffer.from(c.hex, 'hex') : c.text ?? Object.fromEntries(Object.entries({ ...cases.least, ...c.with }).filter(([, v]) => v !== null)));
      const r = await readPosts();
      assert.deepEqual([r.posts.length, r.broken.length], c.ok ? [1, 0] : [0, 1], `${c.what} ${JSON.stringify(r.broken)}`);
    }
    rmSync(at(), { recursive: true });
    for (const c of cases.captions) assert.equal(lib.captionOf(c.raw), c.kept);
    for (const c of cases.texts) assert.equal(lib.postText(c), c.text);
    for (const c of cases.orders) assert.deepEqual(lib.inOrder(c.posts).map((p) => p.id), c.ids);
  });

  await ok('no post and no universe: an empty list', async () => assert.deepEqual(await get(), { posts: [], broken: [], universes: [] }));

  for (const [id, name] of [['sunny-bakery', 'Sunny Bakery'], ['moon-radio', 'Moon Radio']]) put(path.join(library, 'universes', id, 'universe.json'), { format: 1, id, name });
  make('the-last-bun', '--universe', 'sunny-bakery');
  make('night-shift', '--universe', 'moon-radio', '--posted', '2027-01-02');
  make('two-loaves');
  const one = async (id = 'the-last-bun') => (await get()).posts.find((p) => p.id === id)!;

  await ok('a post made by the command: its files for the media route, which sends the video in parts', async () => {
    const list = await get();
    assert.deepEqual([list.universes, list.posts.at(-1)?.id, list.posts.length], [[{ id: 'moon-radio', name: 'Moon Radio' }, { id: 'sunny-bakery', name: 'Sunny Bakery' }], 'night-shift', 3]);
    const p = await one();
    assert.deepEqual([p.title, p.universe, p.caption, p.tags, p.posted, p.video?.bytes, p.cover?.bytes], ['the last bun', 'sunny-bakery', TEXT, ['baking', 'smallshop', 'cartoon'], undefined, MP4.length, PNG.length]);
    assert.equal(p.rev, (JSON.parse(py('show', 'the-last-bun', '--json')) as { rev: string }).rev);
    const r = await scoped(() => media.GET(new Request(`http://localhost:8800/api/media?p=${encodeURIComponent(p.video!.path)}&v=${p.video!.v}`, { headers: { range: 'bytes=100-199' } })));
    assert.deepEqual([r.status, r.headers.get('content-range'), (await r.arrayBuffer()).byteLength], [206, `bytes 100-199/${MP4.length}`, 100]);
  });

  await ok('whose each is: one in no universe, and one whose universe is gone, are in none', async () => {
    put(path.join(library, 'universes', 'moon-radio', 'universe.json'), '{');
    const list = await get();
    const ids = (pick: string) => lib.postsOf(list, pick).map((p) => p.id).sort();   // made in the same second
    assert.deepEqual([ids(''), ids('sunny-bakery'), ids(lib.IN_NONE), lib.toPost(list.posts)], [['night-shift', 'the-last-bun', 'two-loaves'], ['the-last-bun'], ['night-shift', 'two-loaves'], 2]);
    put(path.join(library, 'universes', 'moon-radio', 'universe.json'), { format: 1, id: 'moon-radio', name: 'Moon Radio' });
  });

  await ok('changed by a page\'s click only', async () => {
    const before = readFileSync(file('the-last-bun'), 'utf8');
    for (const headers of [{}, { 'sec-fetch-site': 'same-origin' }, { ...PAGE, origin: 'http://evil.example' }]) {
      const r = await change('the-last-bun', { posted: '2027-01-02' }, headers as Record<string, string>);
      assert.equal(r.status, 403);
      assert.match(r.body.error!, /Posts page/);
    }
    process.env.MOCK = 'boards';
    assert.equal((await change('the-last-bun', { posted: '2027-01-02' })).status, 409);
    delete process.env.MOCK;
    assert.equal(readFileSync(file('the-last-bun'), 'utf8'), before);
  });

  await ok('I posted it, and Undo', async () => {
    const r = await change('the-last-bun', { posted: '2027-01-03' });
    assert.deepEqual([r.status, r.body.post?.posted], [200, '2027-01-03']);
    assert.equal(lib.toPost((await get()).posts), 1);
    assert.equal((await change('the-last-bun', { posted: null })).body.post?.posted, undefined);
  });

  await ok('the caption and the tags: saved over the text they were written on, in the tool\'s words when not', async () => {
    const { rev } = await one();
    const r = await change('the-last-bun', { caption: '--tags=x is no flag\r\nNew ', tags: ['bun', 'хляб ', 'bake_2'], rev });
    assert.deepEqual([r.status, r.body.post?.caption, r.body.post?.tags], [200, '--tags=x is no flag\nNew', ['bun', 'хляб', 'bake_2']], r.body.error);
    assert.deepEqual([await change('the-last-bun', { caption: 'Old', rev })].map((x) => [x.status, x.body.error]), [[422, 'It was changed in the meantime']]);
    const now = (await one()).rev;
    for (const [body, status, said] of [
      [{}, 400, 'Nothing to change'], ['nonsense', 400, 'JSON'], [{ caption: 'x' }, 400, 'rev'], [{ caption: 'x', rev: 5 }, 400, 'rev'], [{ caption: 5, rev: now }, 400, 'text'], [{ tags: 'a b c', rev: now }, 400, 'list'], [{ tags: [1, 2, 3], rev: now }, 400, 'list'],
      [{ posted: '2027-02-30' }, 400, 'day'], [{ posted: 'none' }, 400, 'day'], [{ posted: null, caption: 'x', rev: now }, 400, 'two presses'],
      [{ caption: ' \n', rev: now }, 422, 'It needs a caption'], [{ caption: 'x'.repeat(2001), rev: now }, 422, 'The caption has 2,001 characters, and 2,000 is the most'], [{ caption: 'One #bun', rev: now }, 422, '#bun is a hashtag in the caption'],
      [{ tags: ['a', 'b', ''], rev: now }, 422, 'A post has exactly 3 tags, and this is 2'], [{ tags: ['a', 'A', 'b'], rev: now }, 422, '#A is there twice'], [{ tags: ['small shop', 'a', 'b'], rev: now }, 422, '“small shop” is more than one word'], [{ tags: ['small-shop', 'a', 'b'], rev: now }, 422, '"small-shop" is no tag'],
    ] as [unknown, number, string][]) {
      const x = await change('the-last-bun', body);
      assert.deepEqual([x.status, x.body.error?.includes(said)], [status, true], `${JSON.stringify(body)} → ${x.status} ${x.body.error}`);
    }
    for (const id of ['gone', '..', '../universes/sunny-bakery']) assert.equal((await change(id, { posted: null })).status, 404);
    assert.equal((await one()).rev, now);
    // the command's own change is there with the next reading
    py('set', 'the-last-bun', '--tags', 'one two three');
    assert.deepEqual((await one()).tags, ['one', 'two', 'three']);
  });

  await ok('a file that is gone takes only itself away; a post that can\'t be read is named', async () => {
    rmSync(at('two-loaves', 'two-loaves.mp4'));
    put(file('broken'), '{');
    symlinkSync(at('the-last-bun'), at('linked'));
    const list = await get();
    const p = list.posts.find((x) => x.id === 'two-loaves')!;
    assert.deepEqual([p.video, !!p.cover, list.posts.length], [undefined, true, 3]);
    assert.deepEqual(list.broken, [{ id: 'broken', why: 'it is no JSON' }, { id: 'linked', why: 'its folder is a link to another place' }]);
    assert.equal((await change('two-loaves', { posted: '2027-01-03' })).status, 200, 'the rest works');
    assert.deepEqual([await change('linked', { posted: null }), await change('broken', { posted: null })].map((x) => x.status), [422, 422]);
    for (const id of ['broken', 'linked']) rmSync(at(id), { recursive: true });
  });

  await ok('no library: 503, and nothing written', async () => {
    process.env.HARNESS_LIBRARY = path.join(root, 'away', 'library');
    assert.deepEqual(await get(), { posts: [], broken: [], universes: [], note: 'Studio folder missing' });
    assert.equal((await change('the-last-bun', { posted: null })).status, 503);
    process.env.HARNESS_LIBRARY = library;
    assert.ok(!existsSync(path.join(root, 'away')));
  });

  await ok('the menu: with no post the same markup as without the page, and with one a part at its top, a row each', async () => {
    const { PathnameContext, SearchParamsContext } = await import('next/dist/shared/lib/hooks-client-context.shared-runtime');
    const { Sidebar } = await import('../src/components/shell/Sidebar');
    const { takePosts } = await import('../src/components/data/posts');
    const at = (query: string) => renderToStaticMarkup(createElement(PathnameContext.Provider, { value: '/posts' }, createElement(SearchParamsContext.Provider, { value: new URLSearchParams(query) as never }, createElement(Sidebar))));
    const before = at('');
    const list = await get();
    takePosts({ ...list, posts: [] });
    assert.equal(at(''), before, 'universes alone draw nothing');
    takePosts({ ...list, posts: [], broken: [{ id: 'x', why: 'it is no JSON' }] });
    assert.match(at(''), /aria-label="Posts, All"/, 'the only one can\'t be read: the page that says so stays in the menu');
    takePosts(list);
    const part = /<div data-posts-menu="".*?<\/div><\/div>/;
    const now = at('universe=sunny-bakery');
    assert.equal(now.replace(part, ''), before);
    const rows = [...part.exec(now)![0].matchAll(/<a [^>]*>/g)].map(([a]) => [/aria-label="([^"]*)"/.exec(a)![1], /href="([^"]*)"/.exec(a)![1], a.includes('aria-current="page"')]);
    assert.deepEqual(rows, [['Posts, All, 1 to post', '/posts', false], ['Posts, Moon Radio', '/posts?universe=moon-radio', false], ['Posts, Sunny Bakery, 1 to post', '/posts?universe=sunny-bakery', true], ['Posts, In no universe', '/posts?universe=none', false]]);
    assert.match(at('universe=gone'), /aria-label="Posts, All, 1 to post"[^>]*aria-current="page"|aria-current="page"[^>]*aria-label="Posts, All, 1 to post"/, 'one that is gone: all of them');
  });

  await ok('what Alma is told: whose posts are shown, up to 12 of them, and the command', async () => {
    const { postsContext } = await import('../src/components/posts/context');
    const list = await get();
    assert.deepEqual(postsContext(undefined, '', ''), { pinned: 'Posts' });
    assert.deepEqual(postsContext(list, 'sunny-bakery', 'Sunny Bakery'), { pinned: 'Posts · Sunny Bakery · 1 to post', chip: { id: 'keep:posts', label: 'Posts · 1', ref: 'The Posts page: finished videos for Instagram. The user looks at the universe Sunny Bakery (sunny-bakery).\nOnly post.py makes or changes a post, and only the user posts it: .venv/bin/python tools/blender/post.py --help\n- the-last-bun: the last bun · to post' } });
    assert.match(postsContext(list, '', 'All posts').chip!.ref!, /all of them[^]*- night-shift: night shift · posted 2027-01-02/);
    const { pageHref } = await import('../src/components/shell/AlmaText');
    assert.deepEqual(['/posts', '/posts?universe=sunny-bakery', '/posts/x'].map((to) => pageHref('library', to)?.href), ['/posts', '/posts?universe=sunny-bakery', undefined], 'the links she may give');
    assert.match(postsContext({ ...list, posts: Array.from({ length: 14 }, (_, i) => ({ ...list.posts[0], id: `p-${i}` })) }, '', 'All posts').chip!.ref!, /- p-11: [^\n]*\n- and 2 more$/);
  });

  await ok('saving: fetched whole and shared at once; a second tap where the first is too old; closed, broken off, stopped, and a phone that takes no file', async () => {
    const { megabytes, saver, saveWay } = await import('../src/components/posts/save');
    type State = import('../src/components/posts/save').SaveState;
    const bytes = 3000;
    const fail = (name: string) => Object.assign(new Error(name), { name });
    /** A saver with a browser whose share sheet answers in turn: '' is a file saved. */
    const made = (answers: string[], { got = bytes, can = true, hang = false } = {}) => {
      const shown: string[] = [];
      const shared: string[] = [];
      let fetched = 0;
      const b = {
        fetch: async (_: string, { signal }: { signal: AbortSignal }) => {
          fetched++;
          if (hang) return new Promise<Response>((_, no) => { signal.addEventListener('abort', () => no(fail('AbortError'))); });
          return new Response(new ReadableStream({ start(c) { c.enqueue(new Uint8Array(got - 1000)); c.enqueue(new Uint8Array(1000)); c.close(); } }));
        },
        canShare: () => can,
        share: async (d: { files: File[] }) => { shared.push(`${Object.keys(d).join()} ${d.files[0].name} ${d.files[0].type} ${d.files[0].size}`); const no = answers.shift(); if (no) throw fail(no); },
      };
      const s = saver({ url: '/x', name: 'the-last-bun.mp4', type: 'video/mp4', bytes }, b, (x: State) => { if (shown.at(-1) !== x.step) shown.push(x.step); });
      return { s, shown, shared, fetched: () => fetched, tap: async () => { s.tap(); await new Promise((r) => setTimeout(r, 15)); } };
    };
    const whole = 'files the-last-bun.mp4 video/mp4 3000';
    const quick = made(['', '']);
    await quick.tap();
    assert.deepEqual([quick.shown, quick.shared], [['fetching', 'idle'], [whole]], 'one tap, files only');
    await quick.tap();
    assert.deepEqual([quick.shared.length, quick.fetched()], [2, 1], 'the file is kept: a second time is at once');
    const big = made(['NotAllowedError', 'AbortError']);
    await big.tap();
    assert.equal(big.shown.at(-1), 'ready');
    await big.tap();
    assert.deepEqual([big.shown.at(-1), big.shared, big.fetched()], ['idle', [whole, whole], 1], 'the sheet was closed: as at the start');
    const left = made(['NotAllowedError', '']);
    await left.tap();
    assert.equal(left.shown.at(-1), 'ready');
    left.s.drop();
    assert.equal(left.shown.at(-1), 'idle', 'the page was left: as at the start, also when it comes back');
    await left.tap();
    assert.deepEqual([left.shown.at(-1), left.fetched(), left.shared.length], ['idle', 2, 2], 'and fetched again');
    const never = made(['NotAllowedError', 'NotAllowedError']);
    await never.tap(); await never.tap();
    assert.equal(never.shown.at(-1), 'link', 'refused straight from a tap');
    const short = made([], { got: 2000 });
    await short.tap();
    assert.deepEqual([short.shown.at(-1), short.shared], ['broken', []]);
    const odd = made([], { can: false });
    await odd.tap();
    assert.equal(odd.shown.at(-1), 'link');
    const slow = made([], { hang: true });
    await slow.tap();
    assert.equal(slow.shown.at(-1), 'fetching');
    await slow.tap();
    assert.equal(slow.shown.at(-1), 'idle', 'Stop');
    await slow.tap();
    await made(['']).tap();
    assert.equal(slow.shown.at(-1), 'idle', 'another one stops it');
    await slow.tap();
    slow.s.drop();
    await new Promise((r) => setTimeout(r, 5));
    assert.equal(slow.shown.at(-1), 'idle', 'the page is left');
    const b = { fetch: async () => new Response(), share: async () => {}, canShare: () => true };
    assert.deepEqual([saveWay(true, 'video/mp4', b), saveWay(true, 'video/mp4', { ...b, canShare: () => false }), saveWay(true, 'video/mp4', { fetch: b.fetch }), saveWay(false, 'video/mp4', b)], ['share', 'files', 'files', 'computer']);
    assert.deepEqual([megabytes(37_200_000), megabytes(12_400_000, 37_200_000), megabytes(1_240_000), megabytes(20_000)], ['37', '12', '1.2', '0.1']);
  });

  rmSync(root, { recursive: true, force: true, maxRetries: 5 });
  console.log(`\nposts-test: all ${n} checks passed`);
  process.exit(0);
}

main().catch((e: unknown) => { console.error(e); rmSync(root, { recursive: true, force: true, maxRetries: 5 }); process.exit(1); });
