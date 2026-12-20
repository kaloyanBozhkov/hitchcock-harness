// npx tsx scripts/idea-attach-test.ts
// Files attached with the idea on the New film form (a film started from an idea that comes with its own HTML file). Before the film exists the
// files wait in harness/uploads/.new/<form id>/; at Start they are copied into the film's refs/ and Alma's first message
// names each. Everything here runs under a temporary folder: a stand-in film repo whose new_film.py only makes the
// folder, a stand-in drive, its own harness folder, and Alma in dry run (her messages go to a file).
import assert from 'node:assert/strict';
import { promises as fs } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { SETUP_DEFAULTS, setupLine } from '../src/lib/newFilm';

void (async () => {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), 'hh-idea-attach-'));
  const repo = path.join(root, 'repo');
  const harness = path.join(root, 'harness');
  process.env.HARNESS_DIR = harness;
  process.env.HARNESS_FILM_REPO = repo;
  process.env.HARNESS_DRIVE_ROOT = root;
  process.env.HARNESS_OTHER_REPOS = '';
  process.env.HARNESS_FINAL_CUTS = '';
  process.env.HARNESS_ALMA_DRYRUN = '1';
  process.env.HARNESS_ALMA_DRYRUN_FILE = path.join(root, 'alma-dryrun.jsonl');

  const up = await import('../src/server/uploads');
  const { postUpload, getUpload } = await import('../src/server/uploadRoute');
  const nf = await import('../src/server/actions/newFilm');

  let n = 0;
  const ok = async (what: string, f: () => Promise<void> | void) => { await f(); n++; console.log(`ok · ${what}`); };
  const enc = (s: string) => new TextEncoder().encode(s);
  const HTML = '<!doctype html><title>Tide chart</title><script>alert(1)</script>';

  // the stand-in film repo: new_film.py makes the folder with refs/ (and a notes.md there already, for the name clash)
  await fs.mkdir(path.join(repo, 'assets', 'films'), { recursive: true });
  await fs.mkdir(path.join(repo, 'tools', 'film'), { recursive: true });
  await fs.writeFile(path.join(repo, 'tools', 'film', 'new_film.py'), [
    'import os, sys',
    'film = sys.argv[1]',
    "os.makedirs(os.path.join(film, 'refs', 'research'))",
    "open(os.path.join(film, 'refs', 'notes.md'), 'w').write('made by new_film.py\\n')",
    "open(os.path.join(film, 'brief.md'), 'w').write('# brief\\n')",
    "print('  made: refs/research, refs/notes.md, brief.md')",
    "print('  films.txt: added')",
  ].join('\n'));

  const ID = 'form-0123456789abcdef';
  const thread = up.pendingThread(ID)!;
  const pendingDir = path.join(harness, 'uploads', '.new', ID);

  await ok('a bad form id makes no pending thread (too short, a slash, dots)', () => {
    for (const bad of ['short', '../../etc', 'abc/defghijk', '..', '', 'a'.repeat(65), 'abcdefgh.x']) assert.equal(up.pendingThread(bad), undefined, bad);
    assert.equal(thread, `.new/${ID}`);
  });

  let html: Awaited<ReturnType<typeof up.saveUpload>>;
  await ok('an HTML file is kept in the pending area, as plain text', async () => {
    html = await up.saveUpload(thread, 'Tide Chart.html', 'text/html', enc(HTML));
    assert.equal(path.dirname(html.path), pendingDir);
    assert.match(html.file, /^\d{8}-\d{6}-tide-chart\.html$/);
    assert.equal(html.name, 'Tide Chart.html');
    assert.equal(html.type, 'text/plain; charset=utf-8');
    assert.equal(await fs.readFile(html.path, 'utf8'), HTML);
  });

  await ok('the other plain text kinds are text too; an unknown one stays a download', () => {
    for (const e of ['html', 'htm', 'css', 'js', 'ts', 'tsx', 'py', 'xml', 'yaml', 'yml', 'log', 'txt', 'srt']) assert.equal(up.uploadType(`a.${e}`), 'text/plain; charset=utf-8', e);
    assert.equal(up.uploadType('a.exe'), 'application/octet-stream');
  });

  await ok('the HTML file is served back as a download, never as a page', async () => {
    const r = await getUpload(new Request(`http://x/api/films/new/upload?p=${ID}&f=${html.file}`), thread);
    assert.equal(r.status, 200);
    assert.equal(r.headers.get('content-type'), 'application/octet-stream');
    assert.equal(r.headers.get('content-disposition'), 'attachment');
    assert.equal(r.headers.get('x-content-type-options'), 'nosniff');
  });

  let second: { file: string };
  let notes: { file: string };
  let parted: { file: string; path: string };
  await ok('through the route: a whole file, and one in two parts', async () => {
    const post = (body: Uint8Array, headers: Record<string, string>) =>
      postUpload(new Request(`http://x/api/films/new/upload?p=${ID}`, { method: 'POST', body: body as BodyInit, headers: { 'content-length': String(body.length), ...headers } }), thread);
    // the same page again: its kept name differs by the stamp, and in refs/ it becomes tide-chart-2.html
    let r = await post(enc('second copy'), { 'content-type': 'text/html', 'x-file-name': encodeURIComponent('Tide Chart.html') });
    assert.equal(r.status, 201);
    second = (await r.json()) as { file: string };
    r = await post(enc('the user\'s notes'), { 'content-type': 'text/markdown', 'x-file-name': 'notes.md' });
    assert.equal(r.status, 201);
    notes = (await r.json()) as { file: string };
    const a = enc('hello '), b = enc('world');
    const common = { 'content-type': 'text/plain', 'x-file-name': 'seed.txt', 'x-upload-id': 'up-12345678', 'x-upload-parts': '2', 'x-upload-size': String(a.length + b.length) };
    r = await post(a, { ...common, 'x-upload-part': '0', 'x-upload-offset': '0' });
    assert.deepEqual(await r.json(), { received: a.length });
    // the part waits under .incoming/, flat: the form's id does not make a folder there
    assert.deepEqual(await fs.readdir(path.join(harness, 'uploads', '.incoming')), [`.new--${ID}--up-12345678.part`]);
    r = await post(b, { ...common, 'x-upload-part': '1', 'x-upload-offset': String(a.length) });
    assert.equal(r.status, 201);
    parted = (await r.json()) as { file: string; path: string };
    assert.equal(path.dirname(parted.path), pendingDir);
    assert.equal(await fs.readFile(parted.path, 'utf8'), 'hello world');
  });

  await ok('a path out of the pending area is refused', async () => {
    for (const bad of ['../x', '..', '.hidden', 'a/b', '../../../etc/passwd', '']) assert.equal(up.uploadPath(thread, bad), undefined, bad);
    const r = await getUpload(new Request(`http://x/?p=${ID}&f=${encodeURIComponent('../../writes.log')}`), thread);
    assert.equal(r.status, 404);
    const bad = (body: Record<string, unknown>) => assert.throws(() => nf.parseNewFilm({ title: 'T', ratio: '9:16', code: 'TT', ...body }), nf.NewFilmError);
    bad({ pending: ID, attachments: ['../../../etc/passwd'] });
    bad({ pending: ID, attachments: ['a/b.html'] });
    bad({ pending: '../..', attachments: [html.file] });
    bad({ attachments: [html.file] });
    bad({ pending: ID, attachments: 'x' });
    const p = nf.parseNewFilm({ title: 'T', ratio: '9:16', code: 'TT', pending: ID, attachments: [html.file, html.file] });
    assert.deepEqual(p.pending, { id: ID, files: [html.file] });
    assert.equal(nf.parseNewFilm({ title: 'T', ratio: '9:16', code: 'TT', pending: ID, attachments: [] }).pending, undefined);
  });

  await ok('a file that is no longer kept stops Start before the folder is made', async () => {
    const input = nf.parseNewFilm({ title: 'Gone Away', idea: 'x', ratio: '9:16', code: 'GA', pending: ID, attachments: [html.file, '20260101-000000-gone.png'] });
    await assert.rejects(nf.startFilm(input), (e: unknown) => e instanceof nf.NewFilmError && e.status === 409 && /20260101-000000-gone\.png/.test(e.message));
    await assert.rejects(fs.lstat(path.join(repo, 'assets', 'films', 'gone-away')));
    assert.ok(await fs.lstat(html.path), 'the kept files stay');
  });

  await ok('a file taken back out (its chip removed) goes from the pending area', async () => {
    const extra = await up.saveUpload(thread, 'unwanted.png', 'image/png', enc('png'));
    await up.dropPendingFile(ID, extra.file);
    await assert.rejects(fs.lstat(extra.path));
    await up.dropPendingFile(ID, '../../writes.log');   // nothing outside is touched
  });

  const slug = 'tide-chart-game';
  const film = path.join(repo, 'assets', 'films', slug);
  let message = '';
  await ok('Start: the files go into refs/, a name taken gets -2, and the pending area is emptied', async () => {
    const leftover = await up.saveUpload(thread, 'not-sent.txt', 'text/plain', enc('left'));   // its chip was not sent
    const input = nf.parseNewFilm({ title: 'Tide chart game', idea: 'A tide chart that plays itself.', ratio: '16:9', code: 'TCG', pending: ID, attachments: [html.file, second.file, notes.file, parted.file] });
    const r = await nf.startFilm(input);
    message = r.message;
    const refs = path.join(film, 'refs');
    assert.deepEqual(r.attached?.failed, []);
    assert.deepEqual(r.attached?.moved.map((m) => path.relative(refs, m.to)), ['tide-chart.html', 'tide-chart-2.html', 'notes-2.md', 'seed.txt']);
    assert.equal(await fs.readFile(path.join(refs, 'tide-chart.html'), 'utf8'), HTML);
    assert.equal(await fs.readFile(path.join(refs, 'tide-chart-2.html'), 'utf8'), 'second copy');
    assert.equal(await fs.readFile(path.join(refs, 'notes.md'), 'utf8'), 'made by new_film.py\n', 'never overwritten');
    assert.equal(await fs.readFile(path.join(refs, 'notes-2.md'), 'utf8'), 'the user\'s notes');
    assert.equal(await fs.readFile(path.join(refs, 'seed.txt'), 'utf8'), 'hello world');
    await assert.rejects(fs.lstat(pendingDir), 'the pending folder is gone');
    await assert.rejects(fs.lstat(leftover.path));
    // each copy is a line of writes.log
    const log = await fs.readFile(path.join(harness, 'writes.log'), 'utf8');
    assert.match(log, new RegExp(`copy\\tassets/films/${slug}/refs/tide-chart\\.html\\tfrom .*attached with the idea`));
  });

  await ok('Alma\'s first message names each file by its path in the film and says to read them first', async () => {
    const p = `assets/films/${slug}/refs`;
    assert.ok(message.includes(`The idea, in the user's words:\n\nA tide chart that plays itself.\n\nThe user attached 4 files with the idea, now in the film folder: ${p}/tide-chart.html, ${p}/tide-chart-2.html, ${p}/notes-2.md, ${p}/seed.txt. Read them before writing the story.\n\nmade:`), message);
    assert.ok(message.startsWith(`<harness-action kind="new-film" slug="${slug}"/> A new film: Tide chart game. The folder was made with new_film.py (output below).`));
    const sent = await fs.readFile(process.env.HARNESS_ALMA_DRYRUN_FILE!, 'utf8');
    assert.ok(sent.includes('Read them before writing the story.'), 'the dry run recorded the message');
  });

  await ok('the first message without files is the same as before', () => {
    const setup = { ...SETUP_DEFAULTS, code: 'AB' };
    const m = nf.firstMessage('ab', 'A B', setup, 'idea', 'out', nf.attachedLines('ab', repo, undefined));
    assert.ok(m.startsWith('<harness-action kind="new-film" slug="ab"/> A new film: A B. The folder was made with new_film.py (output below). Start stage 1 with the studio-film skill'), m);
    assert.ok(m.endsWith(`Setup defaults are taken at face value: ${setupLine(setup)}. The idea, in the user\'s words:\n\nidea\n\nout`), m);
    assert.equal(nf.attachedLines('ab', repo, { moved: [{ file: 'x', to: path.join(repo, 'assets/films/ab/refs/a.html') }], failed: [] }),
      'The user attached a file with the idea, now in the film folder: assets/films/ab/refs/a.html. Read it before writing the story.\n\n');
  });

  await ok('a file that could not be copied stays where it was kept, and the message says where', async () => {
    const ID2 = 'form-fedcba9876543210';
    const t2 = up.pendingThread(ID2)!;
    const a = await up.saveUpload(t2, 'page.html', 'text/html', enc('p'));
    const refs = path.join(root, 'no-write-refs');
    await fs.mkdir(refs);
    await fs.chmod(refs, 0o500);
    const { Writer } = await import('../src/server/actions/writes');
    const got = await up.adoptPending(ID2, [a.file], refs, new Writer('test', (p) => p));
    await fs.chmod(refs, 0o700);
    assert.equal(got.moved.length, 0);
    assert.equal(got.failed[0].at, a.path);
    assert.ok(await fs.lstat(a.path), 'still kept');
    const words = nf.attachedLines('x', repo, got);
    assert.ok(words.startsWith(`A file attached with the idea could not be copied into assets/films/x/refs/ and is still where the harness kept it: ${a.path} (`), words);
    await assert.rejects(up.adoptPending('../..', [a.file], refs, new Writer('test', (p) => p)));
  });

  await ok('a form left without Start: its pending files go after a day, a fresh one stays', async () => {
    const old = up.pendingThread('form-old-00000000')!;
    const fresh = up.pendingThread('form-new-00000000')!;
    const o = await up.saveUpload(old, 'old.html', 'text/html', enc('o'));
    const f = await up.saveUpload(fresh, 'new.html', 'text/html', enc('n'));
    const twoDays = new Date(Date.now() - 2 * 24 * 3600 * 1000);
    await fs.utimes(o.path, twoDays, twoDays);
    await fs.utimes(path.dirname(o.path), twoDays, twoDays);
    await up.sweepPending();
    await assert.rejects(fs.lstat(path.dirname(o.path)));
    assert.ok(await fs.lstat(f.path));
    // a pending upload sweeps too, the way the first part of an upload sweeps stale parts
    await fs.utimes(f.path, twoDays, twoDays);
    await fs.utimes(path.dirname(f.path), twoDays, twoDays);
    await up.saveUpload(up.pendingThread('form-third-0000000')!, 'x.txt', 'text/plain', enc('x'));
    await assert.rejects(fs.lstat(path.dirname(f.path)));
  });

  await fs.rm(root, { recursive: true, force: true });
  console.log(`\n${n} checks passed`);
  process.exit(0);
})().catch((e) => { console.error(e); process.exit(1); });
