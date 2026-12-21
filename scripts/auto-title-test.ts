// npx tsx scripts/auto-title-test.ts
// A film started with no title is named from its idea (a film once started as "Placeholder title."). The title is made before new_film.py
// runs, so the folder and the code carry it. No real Claude call: a fake titler stands in, and under dry run with none
// injected the fallback is used. Everything runs under a temporary folder (a stand-in film repo and drive, its own
// harness folder, Alma in dry run), as scripts/idea-attach-test.ts does.
import assert from 'node:assert/strict';
import { promises as fs } from 'node:fs';
import os from 'node:os';
import path from 'node:path';

void (async () => {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), 'hh-auto-title-'));
  const repo = path.join(root, 'repo');
  process.env.HARNESS_DIR = path.join(root, 'harness');
  process.env.HARNESS_FILM_REPO = repo;
  process.env.HARNESS_DRIVE_ROOT = root;
  process.env.HARNESS_OTHER_REPOS = '';
  process.env.HARNESS_FINAL_CUTS = '';
  process.env.HARNESS_ALMA_DRYRUN = '1';
  process.env.HARNESS_ALMA_DRYRUN_FILE = path.join(root, 'alma-dryrun.jsonl');

  const ft = await import('../src/server/actions/filmTitle');
  const nf = await import('../src/server/actions/newFilm');
  const { slugOf, TITLE_PLACEHOLDER, CODE_RE } = await import('../src/lib/newFilm');

  let n = 0;
  const ok = async (what: string, f: () => Promise<void> | void) => { await f(); n++; console.log(`ok · ${what}`); };

  // the stand-in new_film.py: makes the folder and a brief.md with the title and code it was given
  await fs.mkdir(path.join(repo, 'assets', 'films'), { recursive: true });
  await fs.mkdir(path.join(repo, 'tools', 'film'), { recursive: true });
  await fs.writeFile(path.join(repo, 'tools', 'film', 'new_film.py'), [
    'import os, sys',
    'a = sys.argv',
    'film = a[1]; title = a[a.index("--title") + 1]; code = a[a.index("--code") + 1]',
    'os.makedirs(film)',
    "open(os.path.join(film, 'brief.md'), 'w').write('# ' + title + '\\n- Code: ' + code + '\\n')",
    "print('  made: brief.md')",
  ].join('\n'));
  const brief = (slug: string) => fs.readFile(path.join(repo, 'assets', 'films', slug, 'brief.md'), 'utf8');
  const body = (b: Record<string, unknown>) => nf.parseNewFilm({ ratio: '9:16', idea: 'A man sells his shadow to a stranger.', ...b });

  let calls = 0;
  const fake = (answer: string | undefined): void => ft.setTitler(async () => { calls++; return answer; });

  await ok('cleaning: quotes, a label, markdown, trailing punctuation, extra lines, too many words', () => {
    assert.equal(ft.cleanTitle('"The Shadow Sale."'), 'The Shadow Sale');
    assert.equal(ft.cleanTitle('Title: “Everyone Takes”!'), 'Everyone Takes');
    assert.equal(ft.cleanTitle('**The Last Ferry**\n\nThis title works because…'), 'The Last Ferry');
    assert.equal(ft.cleanTitle('\n  # Salt and Iron...  \n'), 'Salt and Iron');
    assert.equal(ft.cleanTitle('One Two Three Four Five Six Seven'), 'One Two Three Four Five');
    assert.equal(ft.cleanTitle('Night/Day'), 'Night Day');
    assert.ok(ft.cleanTitle('A'.repeat(200)).length <= ft.TITLE_MAX);
    for (const bad of ['', '   ', '"…"', '!!!', 'Placeholder title.', 'Untitled']) assert.equal(ft.cleanTitle(bad), '', bad);
  });

  await ok('no title: empty, whitespace, the form\'s placeholder, a stand-in like "Placeholder title."', () => {
    for (const t of ['', '   ', TITLE_PLACEHOLDER, 'The public title', 'Placeholder title.', 'placeholder']) {
      const p = body({ title: t, code: '' });
      assert.equal(p.title, '', t);
      assert.equal(p.code, '');
    }
    assert.equal(body({ title: 'The Placeholder Years', code: 'TPY' }).title, 'The Placeholder Years');
    assert.throws(() => body({ title: 'A Real One', code: '' }), nf.NewFilmError, 'a typed title still needs its code');
  });

  await ok('fallback: the first meaningful words of the idea; with no idea, Untitled and the date', () => {
    assert.equal(ft.fallbackTitle('a man who sells his shadow to a stranger'), 'Man Who Sells His');
    assert.equal(ft.fallbackTitle('Alma, please make a film about the lighthouse keeper'), 'Lighthouse Keeper');
    assert.equal(ft.fallbackTitle('', new Date('2026-12-14T10:00:00Z')), 'Untitled 2026-12-14');
    assert.equal(ft.fallbackTitle('  ...  '), `Untitled ${new Date().toISOString().slice(0, 10)}`);
  });

  await ok('an empty title with an idea: the titler\'s title names the folder, the code and Alma\'s first message', async () => {
    fake('"The Shadow Sale."');
    const r = await nf.startFilm(body({ title: '', code: '' }));
    assert.equal(r.title, 'The Shadow Sale');
    assert.equal(r.slug, 'the-shadow-sale');
    assert.equal(r.code, 'TSS');
    assert.equal(r.titleMade, true);
    assert.equal(await brief('the-shadow-sale'), '# The Shadow Sale\n- Code: TSS\n');
    assert.ok(r.message.includes('A new film: The Shadow Sale. The user left the title empty, so the harness made this one from the idea; say it back to the user first'), r.message);
    assert.ok(!/placeholder/i.test(r.message + r.cmd));
  });

  await ok('a typed title is used unchanged and the titler is not called', async () => {
    calls = 0;
    fake('Never Used');
    const r = await nf.startFilm(body({ title: 'Grey  Harbour', code: 'GH' }));
    assert.equal(calls, 0);
    assert.equal(r.title, 'Grey Harbour');
    assert.equal(r.code, 'GH');
    assert.equal(r.titleMade, undefined);
    assert.ok(!r.message.includes('left the title empty'));
  });

  await ok('a collision: the made title gets a number (folder) and the code a digit, never a refusal', async () => {
    fake('The Shadow Sale');
    const r = await nf.startFilm(body({ title: '', code: '' }));
    assert.equal(r.title, 'The Shadow Sale 2');
    assert.equal(r.slug, 'the-shadow-sale-2');
    assert.equal(r.code, 'TSS2');
    fake('New');   // "new" is a harness route: never a film folder
    const s = await nf.startFilm(body({ title: '', code: '' }));
    assert.equal(s.slug, 'new-2');
  });

  await ok('a titler that fails, says nothing usable, or takes too long: the fallback', async () => {
    ft.setTitler(async () => { throw new Error('claude exited 1'); });
    assert.deepEqual(await ft.makeTitle({ idea: 'a lighthouse keeper', files: [] }), { title: 'Lighthouse Keeper', by: 'fallback' });
    fake('...');
    assert.equal((await ft.makeTitle({ idea: 'a lighthouse keeper', files: [] })).by, 'fallback');
    let aborted = false;
    ft.setTitler((_a, signal) => new Promise((resolve) => { signal.addEventListener('abort', () => { aborted = true; }); setTimeout(() => resolve('Too Late'), 2000); }));
    const t0 = Date.now();
    assert.deepEqual(await ft.makeTitle({ idea: 'a lighthouse keeper', files: [] }, { timeoutMs: 100 }), { title: 'Lighthouse Keeper', by: 'fallback' });
    assert.ok(Date.now() - t0 < 1000);
    assert.ok(aborted, 'the call is stopped at the time limit');
    // and the film starts all the same
    ft.setTitler(async () => { throw new Error('no login'); });
    const r = await nf.startFilm(body({ title: '', code: '', idea: '' }));
    assert.equal(r.title, `Untitled ${new Date().toISOString().slice(0, 10)}`);
    assert.match(r.code, CODE_RE);
  });

  await ok('dry run with no titler injected: no Claude call, the fallback', async () => {
    ft.setTitler(null);
    assert.deepEqual(await ft.makeTitle({ idea: 'Two sisters inherit a failing circus', files: [] }), { title: 'Two Sisters Inherit Failing', by: 'fallback' });
  });

  await ok('the prompt holds the idea and the attached files\' names', () => {
    const p = ft.titlePrompt({ idea: 'A seed story', files: ['tide-chart.html'] });
    assert.ok(p.includes('1 to 5 words') && p.includes('A seed story') && p.includes('tide-chart.html'));
    assert.equal(slugOf('The Shadow Sale 2'), 'the-shadow-sale-2');
  });

  // each film started above sent its first message to a dry-run Alma, recorded (alma-dryrun.jsonl) after startFilm
  // returned: wait until every one has finished writing, at most 5 s, before the folder goes
  const { allAlmas } = await import('../src/server/claude/process');
  for (const t0 = Date.now(); allAlmas().some((a) => a.busy) && Date.now() - t0 < 5000;) await new Promise((r) => setTimeout(r, 20));
  await fs.rm(root, { recursive: true, force: true });
  console.log(`\n${n} checks passed`);
  process.exit(0);
})().catch((e) => { console.error(e); process.exit(1); });
