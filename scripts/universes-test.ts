// npx tsx scripts/universes-test.ts
// The app's side of the universes (src/server/library/universes.ts, src/lib/universe.ts, /api/universes) on a temp library, with the studio's own
// universe.py and model.py: what the app reads and the tool reads alike (studio/tools/blender/fixtures/universe-cases.json); made and changed by a page's
// click only, in the tool's own words when it refuses; a file that can't be read is named and the rest shows; a new model goes into the picked one, and one
// that is gone is refused before anything is made; a model deleted for good is in none; its brand, whole and with parts missing; what Alma is told with a universe picked, and that without one every
// word is as before. Every meta.json keeps its bytes. The temp folder is deleted after.
import assert from 'node:assert/strict';
import { AsyncLocalStorage } from 'node:async_hooks';
import { spawnSync } from 'node:child_process';
import { chmodSync, existsSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, renameSync, rmSync, symlinkSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';

// Next's server sets this before any of its modules load; the routes below run in a stand-in request scope
(globalThis as { AsyncLocalStorage?: unknown }).AsyncLocalStorage = AsyncLocalStorage;

const root = realpathSync(mkdtempSync(path.join(os.tmpdir(), 'hh-worlds-')));
const STUDIO = path.resolve('studio');
const library = path.join(root, 'assets', 'library');
const told = path.join(root, 'alma.jsonl');
const put = (file: string, data: unknown = 'x'): string => { mkdirSync(path.dirname(file), { recursive: true }); writeFileSync(file, typeof data === 'string' ? data : JSON.stringify(data)); return file; };
mkdirSync(library, { recursive: true });
const blender = put(path.join(root, 'blender'), '#!/bin/sh\n');
chmodSync(blender, 0o755);
Object.assign(process.env, { HARNESS_FILM_REPO: STUDIO, HARNESS_DRIVE_ROOT: path.join(root, 'assets'), HARNESS_LIBRARY: library, HARNESS_DIR: path.join(root, 'harness'), HARNESS_ALMA_DRYRUN: '1', HARNESS_ALMA_DRYRUN_FILE: told, HARNESS_NO_CUT_WATCH: '1', PYTHONDONTWRITEBYTECODE: '1', BLENDER_BIN: blender });
for (const k of ['MOCK', 'HARNESS_AGENT']) delete process.env[k];

let n = 0;
const ok = async (what: string, f: () => Promise<void> | void): Promise<void> => { await f(); n++; console.log(`ok · ${what}`); };
const file = (id: string): string => path.join(library, 'universes', id, 'universe.json');
const raw = (id: string): string => readFileSync(file(id), 'utf8');
const meta = (id: string): string => path.join(library, 'models', id, 'meta.json');
interface Answer { status: number; body: { universe?: { id: string; name: string; was: string[]; style?: string; characters: string[]; voices: object }; universes?: { id: string }[]; broken?: { id: string; why: string }[]; error?: string; view?: { id: string; universes: string[] } } }

async function main(): Promise<void> {
  const { pythonBin } = await import('../src/server/config');
  const { briefProject } = await import('../src/lib/project');
  const { andWords, universeOf } = await import('../src/lib/universe');
  const { readUniverses } = await import('../src/server/library/universes');
  const { discard, newModel, parseNewModel, remove } = await import('../src/server/workshop/actions');
  const { workshopList, workshopView } = await import('../src/server/workshop/view');
  const { listContext, modelContext } = await import('../src/components/workshop/context');
  const { workAsyncStorage } = await import('next/dist/server/app-render/work-async-storage.external');
  const all = await import('../src/app/api/universes/route');
  const each = await import('../src/app/api/universes/[id]/route');
  const models = await import('../src/app/api/workshop/route');
  const scoped = <T>(fn: () => T): T => workAsyncStorage.run({ route: '/api/universes', forceStatic: true } as never, fn) as T;

  const PAGE = { host: 'localhost:8800', origin: 'http://localhost:8800', 'sec-fetch-site': 'same-origin', 'sec-fetch-mode': 'cors' };
  const answer = async (r: Response): Promise<Answer> => ({ status: r.status, body: (await r.json()) as Answer['body'] });
  const req = (method: string, body: unknown, headers: Record<string, string> = PAGE) => new Request('http://localhost:8800/api/universes', { method, headers, body: typeof body === 'string' ? body : JSON.stringify(body) });
  const get = async () => answer(await scoped(() => all.GET()));
  const post = async (body: unknown, headers?: Record<string, string>) => answer(await scoped(() => all.POST(req('POST', body, headers))));
  const change = async (id: string, body: unknown, headers?: Record<string, string>) => answer(await scoped(() => each.PUT(req('PUT', body, headers), { params: Promise.resolve({ id }) } as never)));
  const make = async (body: object) => answer(await scoped(() => models.POST(req('POST', body))));
  const model = (id: string, name: string, style: string) => {
    const r = spawnSync(pythonBin(), [path.join(STUDIO, 'tools', 'blender', 'model.py'), 'new', id, '--name', name, '--type', 'character', '--style', style, '--asked', 'x'], { cwd: STUDIO, encoding: 'utf8', env: process.env });
    assert.equal(r.status, 0, r.stderr);
  };
  /** The last message to Alma, without the folder this app is in: its name may hold any word. */
  const lastTold = (): string => (JSON.parse(readFileSync(told, 'utf8').trim().split('\n').at(-1)!) as { text: string }).text.replaceAll(path.resolve('.'), '<app>');
  model('grumpy-baker', 'Grumpy Baker', 'cute');
  model('tired-cat', 'Tired Cat', 'blocky');
  const metas = () => ['grumpy-baker', 'tired-cat'].map((id) => readFileSync(meta(id), 'utf8')).join();
  const before = metas();

  await ok('what the tool answers too: a brief\'s project, whose film it is, and which file can be read', async () => {
    const cases = JSON.parse(readFileSync(path.join(STUDIO, 'tools', 'blender', 'fixtures', 'universe-cases.json'), 'utf8')) as { briefs: { what: string; brief: string; project: string | null }[]; universes: { id: string; name: string; was?: string[] }[]; of: { project: string | null; id: string | null }[]; files: { what: string; file?: unknown; text?: string; hex?: string; ok: boolean }[] };
    for (const c of cases.briefs) assert.equal(briefProject(c.brief) ?? null, c.project, c.what);
    const universes = cases.universes.map((u) => ({ was: [], characters: [], voices: {}, moments: [], brand: {}, ...u }));
    for (const c of cases.of) assert.equal(universeOf(c.project, universes)?.id ?? null, c.id, JSON.stringify(c));
    for (const c of cases.files) {
      put(file('x'), c.text ?? JSON.stringify(c.file ?? null));
      if (c.hex) writeFileSync(file('x'), Buffer.from(c.hex, 'hex'));
      const r = await readUniverses();
      assert.deepEqual([r.universes.length, r.broken.length], c.ok ? [1, 0] : [0, 1], `${c.what} ${JSON.stringify(r.broken)}`);
    }
    rmSync(path.join(library, 'universes'), { recursive: true });
    assert.deepEqual([andWords(['A']), andWords(['A', 'B']), andWords(['A', 'B', 'C'])], ['A', 'A and B', 'A, B and C']);
  });

  const form = { name: 'Flour Mouse', idea: 'a small mouse who bakes', style: 'cute', height: 1 };
  let plainMessage = '';
  await ok('with no universe there: nothing about one in the list, in what Alma sees, or in a new model\'s message', async () => {
    const list = await workshopList();
    assert.deepEqual([list.universes, list.brokenUniverses], [[], []]);
    assert.deepEqual(listContext(list), { pinned: 'Workshop · 2 models', chip: { id: 'keep:workshop', label: 'Models in the Workshop · 2', ref: `Folder: ${list.root}\n${list.models.map((m) => `- ${m.id}: ${m.name} · ${m.style} · draft · round 1`).join('\n')}` } });
    assert.ok(!/universe/i.test(JSON.stringify(modelContext(await workshopView('tired-cat'), 'tired-cat'))));
    await newModel(parseNewModel(form));
    plainMessage = lastTold();
    assert.ok(!/universe/i.test(plainMessage));
    rmSync(path.join(library, 'models', 'flour-mouse'), { recursive: true });
  });

  await ok('made and changed by a page\'s click only', async () => {
    for (const headers of [{}, { 'sec-fetch-site': 'same-origin' }, { ...PAGE, origin: 'http://evil.example' }]) {
      assert.equal((await post({ name: 'Sunny Bakery' }, headers as Record<string, string>)).status, 403);
      assert.equal((await change('sunny-bakery', { name: 'X' }, headers as Record<string, string>)).status, 403);
    }
    process.env.MOCK = 'boards';
    assert.deepEqual([(await post({ name: 'X' })).status, (await change('x', { name: 'X' })).status], [409, 409]);
    delete process.env.MOCK;
    assert.ok(!existsSync(path.join(library, 'universes')));
  });

  await ok('new: its id is made from its name, and what is wrong is said', async () => {
    const r = await post({ name: ' Sunny   Bakery ', style: 'cute', characters: ['grumpy-baker', 'tired-cat'] });
    assert.deepEqual([r.status, r.body.universe], [201, { id: 'sunny-bakery', name: 'Sunny Bakery', was: [], style: 'cute', characters: ['grumpy-baker', 'tired-cat'], voices: {}, moments: [], brand: {} }]);
    for (const [body, status] of [[{}, 400], [{ name: 'None' }, 400], [{ name: 'x'.repeat(61) }, 400], [{ name: 'X', style: 5 }, 400], [{ name: 'X', characters: 'tired-cat' }, 400], [{ name: 'X', characters: ['../x'] }, 400], ['nonsense', 400], [{ name: 'X', style: 'gone' }, 422], [{ name: 'X', characters: ['nobody'] }, 422]] as [unknown, number][]) assert.equal((await post(body)).status, status, JSON.stringify(body));
    const taken = await post({ name: 'SUNNY bakery' });
    assert.deepEqual([taken.status, taken.body.error], [422, 'Sunny Bakery has that name already']);
    assert.equal((await post({ name: 'Луна' })).body.universe?.id, 'luna');
    assert.equal((await post({ name: '面包' })).body.universe?.id, 'universe');
    const now = (await get()).body as Answer['body'] & { styles: { id: string; name: string }[] };
    assert.deepEqual([now.universes?.map((u) => u.id), now.styles.find((s) => s.id === 'cute')], [['luna', 'sunny-bakery', 'universe'], { id: 'cute', name: 'Cute' }]);
    for (const id of ['luna', 'universe']) rmSync(path.dirname(file(id)), { recursive: true });
  });

  await ok('changed: only what was sent, so that two devices don\'t undo each other', async () => {
    await post({ name: 'Moon Radio' });
    const [a, b] = await Promise.all([change('moon-radio', { in: ['tired-cat'] }), change('moon-radio', { name: 'Moon Radio Two', style: 'blocky' })]);
    assert.deepEqual([a.status, b.status], [200, 200]);
    const now = (await change('moon-radio', { style: null, name: 'Moon Radio' })).body.universe!;
    assert.deepEqual([now.name, now.was, now.style, now.characters], ['Moon Radio', ['Moon Radio Two'], undefined, ['tired-cat']]);
    for (const [id, body, status] of [['moon-radio', {}, 400], ['moon-radio', { in: 'tired-cat' }, 400], ['gone', { name: 'X' }, 404], ['..', { name: 'X' }, 404], ['moon-radio', { name: 'Sunny Bakery' }, 422], ['moon-radio', { in: ['tired-cat'], out: ['tired-cat'] }, 422]] as [string, object, number][]) assert.equal((await change(id, body)).status, status, JSON.stringify(body));
  });

  await ok('its voices: one at a time, in the tool\'s own words when it refuses; who goes takes theirs along', async () => {
    const kept = raw('moon-radio');
    const voice = (of: unknown, v: unknown, how?: unknown) => change('moon-radio', { voice: { of, voice: v, how } });
    assert.deepEqual((await voice('tired-cat', 'gentleman', 'studio')).body.universe?.voices, { 'tired-cat': { voice: 'gentleman', how: 'studio' } });
    assert.deepEqual((await voice('narrator', 'own')).body.universe?.voices, { 'tired-cat': { voice: 'gentleman', how: 'studio' }, narrator: { voice: 'own' } });
    for (const [of, v, how, status] of [['tired-cat', 'gone', undefined, 422], ['grumpy-baker', 'own', undefined, 422], ['tired-cat', 'own', 'loud', 400], ['tired-cat', null, 'raw', 400], ['--name=x', 'own', undefined, 400], ['tired-cat', 5, undefined, 400], [undefined, 'own', undefined, 400]] as const) assert.equal((await voice(of, v, how)).status, status, `${of} ${v} ${how}`);
    assert.equal((await change('moon-radio', { name: 'Other', voice: { of: 'narrator', voice: 'own' } })).status, 400);
    assert.match((await voice('tired-cat', 'gone')).body.error!, /^there is no voice gone/i);
    assert.deepEqual((await change('moon-radio', { out: ['tired-cat'] })).body.universe?.voices, { narrator: { voice: 'own' } });
    await change('moon-radio', { in: ['tired-cat'] });
    assert.deepEqual((await voice('narrator', null)).body.universe?.voices, {});
    assert.equal(raw('moon-radio'), kept);
    assert.ok((await workshopList()).voices.some((v) => v.id === 'gentleman' && v.sample === '/api/voices/gentleman'));
  });

  await ok('the Workshop: whose each is, and what Alma is told of the picked one', async () => {
    const list = await workshopList();
    assert.deepEqual(list.universes.map((u) => [u.id, u.characters]), [['moon-radio', ['tired-cat']], ['sunny-bakery', ['grumpy-baker', 'tired-cat']]]);
    assert.deepEqual((await workshopView('tired-cat'))!.universes, ['Moon Radio', 'Sunny Bakery']);
    const [moon, sunny] = list.universes;
    const lines = listContext(list, moon).chip!.ref!.split('\n');
    assert.deepEqual(lines, ['Universe: Moon Radio (moon-radio) · no usual style yet. The user looks at its characters only; 1 other is not listed. All of it: .venv/bin/python tools/blender/universe.py show moon-radio. Its brand is changed with .venv/bin/python tools/blender/universe.py brand moon-radio: only what is given of --web <address>, --colour "crust=#C98B3C" (all of them at once), --logo <file>, --outro <moment>, --note <words>; none takes a part away', `Folder: ${list.root}`, '- tired-cat: Tired Cat · blocky · draft · round 1']);
    assert.equal(listContext(list, moon).pinned, 'Workshop · Moon Radio · 1 model');
    assert.match(listContext(list, sunny).chip!.ref!, /^Universe: Sunny Bakery \(sunny-bakery\) · usual style cute\. The user looks at its characters only\. All of it: /);
    assert.ok(!/universe/i.test(JSON.stringify(listContext(list))), 'All: as without one');
    assert.match(modelContext(await workshopView('tired-cat'), 'tired-cat').chip!.ref!, /\nIn the universes: Moon Radio, Sunny Bakery\n/);
  });

  await ok('its brand: all of it, with parts missing, and none; a file that is gone takes only itself away', async () => {
    const { Brand } = await import('../src/components/workshop/Brand');
    const { resolveMedia } = await import('../src/server/media');
    const sunny = async () => (await readUniverses()).universes.find((u) => u.id === 'sunny-bakery')!;
    const drawn = async () => renderToStaticMarkup(createElement(Brand, { u: await sunny() })).replaceAll('&amp;', '&');
    const brand = (...args: string[]) => { const r = spawnSync(pythonBin(), [path.join(STUDIO, 'tools', 'blender', 'universe.py'), 'brand', 'sunny-bakery', ...args], { cwd: STUDIO, encoding: 'utf8', env: process.env }); assert.equal(r.status, 0, r.stderr); };
    const kept = raw('sunny-bakery');
    assert.match(await drawn(), /data-brand="none".*No brand yet\. Tell Alma the web address and the colours, and attach the logo\./);
    const card = put(path.join(library, 'moments', 'bakery-outro', 'card.json'), { id: 'bakery-outro', name: 'The sign goes up' });
    const logo = path.join(root, 'logo.png');
    writeFileSync(logo, Buffer.from('89504e470d0a1a0a', 'hex'));
    brand('--web', 'sunnybakery.example', '--colour', 'crust=#C98B3C', 'milk=#FFF8E7', '--logo', logo, '--outro', 'bakery-outro', '--note', 'Friendly, never loud.');
    const full = (await sunny()).brand;
    assert.deepEqual([full.web, full.colours?.length, full.outro, full.note], ['sunnybakery.example', 2, { id: 'bakery-outro', name: 'The sign goes up' }, 'Friendly, never loud.']);
    const there = path.join(path.dirname(file('sunny-bakery')), 'brand', 'logo.png');
    assert.equal((await resolveMedia(full.logo!.path)).real, there, 'the media route finds it');
    const shown = await drawn();
    for (const part of ['data-brand-logo', 'href="https://sunnybakery.example"', '>crust<', 'background:#FFF8E7', 'href="/library?tab=moments&m=bakery-outro"', 'The sign goes up', 'Friendly, never loud.', 'To change any of this, tell Alma.']) assert.ok(shown.includes(part), part);
    rmSync(there);
    assert.deepEqual((await sunny()).brand, { web: full.web, colours: full.colours, note: full.note, outro: full.outro });
    writeFileSync(card, '{');
    assert.deepEqual((await sunny()).brand.outro, { id: 'bakery-outro', name: 'bakery-outro' }, 'a card that cannot be read: by its id');
    rmSync(path.dirname(card), { recursive: true });
    brand('--colour', 'none', '--note', 'none');
    assert.deepEqual((await sunny()).brand, { web: 'sunnybakery.example' });
    const one = await drawn();
    assert.ok(one.includes('sunnybakery.example') && !/data-brand-logo|<ul|data-brand-outro/.test(one), one);
    brand('--web', 'https://photos.example/bun/');
    assert.match(await drawn(), /href="https:\/\/photos\.example\/bun\/".*>photos\.example\/bun</);
    put(file('sunny-bakery'), kept);
  });

  await ok('a new model goes into the picked one, and Alma is told; one that is gone is refused before anything is made', async () => {
    const gone = await make({ ...form, universe: 'gone' });
    assert.deepEqual([gone.status, existsSync(path.join(library, 'models', 'flour-mouse'))], [409, false], gone.body.error);
    const r = await make({ ...form, universe: 'sunny-bakery' });
    assert.deepEqual([r.status, r.body.view?.universes], [201, ['Sunny Bakery']]);
    assert.equal(lastTold(), plainMessage.replace('The app made the model and its bench. ', 'The app made the model and its bench. It belongs to the universe Sunny Bakery. '), 'the same message but for one sentence');
    // the tool can't write it: the model is there all the same, in none, with a line in the log
    writeFileSync(path.join(library, 'universes', '.lock'), '');
    const without = await make({ ...form, name: 'Rye Mouse', universe: 'sunny-bakery' });
    rmSync(path.join(library, 'universes', '.lock'));
    assert.deepEqual([without.status, without.body.view?.universes], [201, []]);
    assert.ok(!lastTold().includes('universe'));
    assert.match(readFileSync(path.join(root, 'harness', 'writes.log'), 'utf8'), /universe\.py set sunny-bakery\tfailed: refused: the universes are being written/);
  });

  await ok('discarded: still on the list; deleted for good: in no universe, since its id can be given again', async () => {
    await discard('flour-mouse', true);
    assert.ok(raw('sunny-bakery').includes('flour-mouse'));
    await remove('flour-mouse');
    assert.ok(!existsSync(meta('flour-mouse')) && !raw('sunny-bakery').includes('flour-mouse'));
  });

  await ok('a file that can\'t be read is left out and named, and a character that is gone is skipped', async () => {
    put(file('moon-radio'), '{');
    put(file('sunny-bakery'), raw('sunny-bakery').replace('"grumpy-baker"', '"grumpy-baker", "long-gone"'));
    const r = (await get()).body;
    assert.deepEqual([r.universes?.map((u) => u.id), r.broken], [['sunny-bakery'], [{ id: 'moon-radio', why: 'it is no JSON' }]]);
    const list = await workshopList();
    assert.deepEqual([list.universes[0].characters, list.brokenUniverses.map((b) => b.id), list.models.length], [['grumpy-baker', 'tired-cat'], ['moon-radio'], 3]);
    assert.equal((await change('moon-radio', { name: 'X' })).status, 422);
    // a linked folder is named too, also one that leads nowhere, and its id is not given again
    for (const [id, to] of [['linked', path.dirname(file('sunny-bakery'))], ['star', 'nowhere']]) symlinkSync(to, path.join(library, 'universes', id));
    assert.deepEqual((await get()).body.broken?.map((b) => b.id), ['linked', 'moon-radio', 'star']);
    assert.equal((await post({ name: 'Star' })).body.universe?.id, 'star-2');
    for (const id of ['linked', 'star', 'star-2']) rmSync(path.join(library, 'universes', id), { recursive: true });
  });

  await ok('what cannot be written is said in a line, never in the tool\'s own trouble', async () => {
    const at = path.join(library, 'universes');
    renameSync(at, `${at}-kept`);
    put(at, 'a file in its place');
    assert.deepEqual([await post({ name: 'X' })].map((r) => [r.status, r.body.error]), [[422, 'Could not be written: File exists']]);
    rmSync(at);
    renameSync(`${at}-kept`, at);
  });

  await ok('no library: 503, and nothing written', async () => {
    process.env.HARNESS_LIBRARY = path.join(root, 'away', 'library');
    const none = (await get()).body;
    assert.deepEqual([none.universes, none.broken, (await post({ name: 'X' })).status, (await change('x', { name: 'X' })).status], [[], [], 503, 503]);
    process.env.HARNESS_LIBRARY = library;
    assert.ok(!existsSync(path.join(root, 'away')));
  });

  await ok('no model\'s meta.json changed', () => assert.equal(metas(), before));

  // the dry-run Almas finish writing (at most 5 s) before the folder goes
  const { allAlmas } = await import('../src/server/claude/process');
  for (const t0 = Date.now(); allAlmas().some((a) => a.busy) && Date.now() - t0 < 5000;) await new Promise((r) => setTimeout(r, 20));
  rmSync(root, { recursive: true, force: true, maxRetries: 5 });
  console.log(`\nuniverses-test: all ${n} checks passed`);
  process.exit(0);
}

main().catch((e: unknown) => { console.error(e); rmSync(root, { recursive: true, force: true, maxRetries: 5 }); process.exit(1); });
