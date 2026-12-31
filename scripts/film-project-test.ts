// npx tsx scripts/film-project-test.ts
// A film's project, from the New film form to the registry: the brief's one line (src/lib/project.ts), written by the
// studio's own new_film.py. Names with odd characters, very long ones and ones with line breaks stay one line that reads
// back as it was kept; other capitals are the same project; a film with no project has the brief it always had. Runs in a
// temporary studio folder whose tools/ is a link to this one's, with Alma in dry run.
import assert from 'node:assert/strict';
import { promises as fs } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { pythonBin } from '../src/server/config';
import { PROJECT_MAX, briefProject, projectAs, projectName } from '../src/lib/project';

void (async () => {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), 'hh-film-project-'));
  const repo = path.join(root, 'repo');
  process.env.HARNESS_PYTHON ??= pythonBin();   // the studio's own, found before the film repo is the temp one
  process.env.HARNESS_DIR = path.join(root, 'harness');
  process.env.HARNESS_FILM_REPO = repo;
  process.env.HARNESS_DRIVE_ROOT = root;
  process.env.HARNESS_OTHER_REPOS = '';
  process.env.HARNESS_FINAL_CUTS = '';
  process.env.HARNESS_ALMA_DRYRUN = '1';
  process.env.HARNESS_ALMA_DRYRUN_FILE = path.join(root, 'alma-dryrun.jsonl');
  const nf = await import('../src/server/actions/newFilm');
  const { buildRegistry } = await import('../src/server/films/registry');

  let n = 0;
  const ok = async (what: string, f: () => Promise<void> | void) => { await f(); n++; console.log(`ok · ${what}`); };

  await fs.mkdir(path.join(repo, 'assets', 'films'), { recursive: true });
  await fs.symlink(path.resolve('studio', 'tools'), path.join(repo, 'tools'));
  let films = 0;
  /** A film started from the form with this project: its brief, and its project in the registry. */
  const start = async (project?: unknown) => {
    const code = `T${++films}`;
    const r = await nf.startFilm(nf.parseNewFilm({ title: `Film ${films}`, code, ratio: '9:16', idea: 'x', project }));
    return { ...r, brief: await fs.readFile(path.join(repo, 'assets', 'films', r.slug, 'brief.md'), 'utf8') };
  };
  const lines = (brief: string) => brief.split('\n').filter((l) => /project/i.test(l));

  await ok('the line, however it is written by hand; prose and other lines are not one', () => {
    for (const l of ['- Project: Night Shift', '**Project:** Night Shift', '- **Project**: **Night Shift**  \r', 'project = Night Shift', '> - Project:Night   Shift'])
      assert.equal(briefProject(`# T\n\n${l}\n- Budget: 1`), 'Night Shift', l);
    for (const l of ['', '- Project:', '- Project: **', '- Project: None', '- Project: <name>', 'The project: a film', '- Projects: two', '- Higgsfield project: abc', '<here: "- Project: <name>">'])
      assert.equal(briefProject(`# T\n\n${l}\n- Budget: 1`), undefined, l);
    const warned: string[] = [];
    assert.equal(briefProject(`# T\n- Project: ${'a'.repeat(PROJECT_MAX + 1)}\n`, (m) => warned.push(m)), undefined);
    assert.equal(warned.length, 1);
  });

  await ok('only above the first "## " heading: a line of the story is no project', () => {
    for (const l of ['Project: Icarus is dead, says Mara.', '**PROJECT:** "I am alive."', '> project = failure, she writes.']) {
      assert.equal(briefProject(`# T\n\n- Budget: 1\n\n## Story\n${l}\n`), undefined, l);
      assert.equal(briefProject(`# T\n\n- Project: Night Shift\n\n## Story\n${l}\n`), 'Night Shift', l);
    }
  });

  await ok('the first line that has a name counts: an empty one above it, or a second one below, does not', () => {
    for (const l of ['- Project:', '- Project: none', '- Project: <name>', `- Project: ${'a'.repeat(PROJECT_MAX + 1)}`])
      assert.equal(briefProject(`# T\n${l}\n- Project: Night Shift\n- Project: Other\n`), 'Night Shift', l);
  });

  await ok('the template brief has no project', async () => assert.equal(briefProject(await fs.readFile('studio/templates/brief.md', 'utf8')), undefined));

  await ok('no project, nothing but spaces, or "none": no line, no --project, nothing in the registry entry', async () => {
    const [a, b, c] = [await start(), await start('  \n '), await start('None')];
    for (const r of [a, b, c]) {
      assert.deepEqual(lines(r.brief).filter((l) => !l.includes('assets/')), []);
      assert.ok(!r.cmd.includes('--project'));
      assert.ok(!('project' in JSON.parse(JSON.stringify(r.film))));
    }
    assert.equal(b.brief, a.brief.replaceAll('Film 1', 'Film 2').replaceAll('film-1', 'film-2').replaceAll('T1', 'T2'));
  });

  await ok('odd names: one line in the brief, which reads back as the name the form kept', async () => {
    for (const [typed, kept] of [
      ['Night Shift', 'Night Shift'],
      ['Нощна смяна · 夜 & "tales" `$(id)` \\n #1 | <b>', 'Нощна смяна · 夜 & "tales" `$(id)` \\n #1 | <b>'],
      ['--title', '--title'],
      ['- Project: x', '- Project: x'],
      ['M*A*S*H', 'M*A*S*H'],
      ['Aspect ratio 16:9 tests', 'Aspect ratio 16:9 tests'],
      ['*Starry*', 'Starry'],
      ['One\r\n- Video: Blender # Two\u0085\u0000Three\tFour', 'One - Video: Blender # Two Three Four'],
      ['Zero\u200bWidth\u202e\ufeff', 'ZeroWidth'],
      ['👩\u200d🚀 Moon', '👩\u200d🚀 Moon'],
      ['ю'.repeat(PROJECT_MAX), 'ю'.repeat(PROJECT_MAX)],
    ]) {
      const r = await start(typed);
      assert.equal(projectName(typed), kept);
      assert.deepEqual(r.brief.split('\n').filter((l) => l.startsWith('- Project')), [`- Project: ${kept}`]);
      assert.equal(r.brief.split('\n').filter((l) => l.startsWith('- ')).length, 8, 'no other line came with it');
      assert.equal(r.film?.project, kept);
      assert.equal(r.film?.title, r.title);
      assert.equal(r.film?.aspect, '9:16');
      assert.ok(r.brief.indexOf('- Aspect ratio:') < r.brief.indexOf('- Project:'), 'below the ratio, which the previz kit looks for first');
    }
  });

  await ok('longer than the limit is refused, and no film is made', () => {
    assert.throws(() => nf.parseNewFilm({ title: 'T', code: 'TT', ratio: '9:16', project: 'a'.repeat(PROJECT_MAX + 1) }), nf.NewFilmError);
  });

  await ok('other capitals: the form writes the spelling used before', async () => {
    const r = await start('  night   SHIFT ');
    assert.ok(r.brief.includes('- Project: Night Shift\n'), lines(r.brief).join());
    assert.equal(projectAs('STRASSE', ['Straße']), 'Straße');
    assert.equal(projectAs('Night Shift 2', ['Night Shift']), 'Night Shift 2');
  });

  await ok('…and lines written by hand share the earliest film\'s spelling in the registry', async () => {
    const byHand = async (slug: string, started: string, project: string) => {
      await fs.mkdir(path.join(repo, 'assets', 'films', slug));
      await fs.writeFile(path.join(repo, 'assets', 'films', slug, 'brief.md'), `# ${slug}\n\nStarted ${started}.\n\n- Project: ${project}\n`);
      await fs.appendFile(path.join(repo, 'films.txt'), `${slug}\n`);
    };
    await byHand('later', '3 Nov 2026', 'HARBOUR tales');
    await byHand('earlier', '1 Nov 2026', 'Harbour Tales');
    const reg = await buildRegistry();
    assert.deepEqual(['later', 'earlier'].map((s) => reg.films.find((f) => f.slug === s)?.project), ['Harbour Tales', 'Harbour Tales']);
  });

  await ok('a film started in a universe is one with its name as the project: Alma\'s first message is the same bytes as with no universe there', async () => {
    const make = async () => {
      const r = await nf.startFilm(nf.parseNewFilm({ title: 'The Last Bun', code: 'BUN', ratio: '9:16', idea: 'Two bakers, one bun.', project: 'Sunny Bakery' }));
      const brief = await fs.readFile(path.join(repo, 'assets', 'films', r.slug, 'brief.md'), 'utf8');
      await fs.rm(path.join(repo, 'assets', 'films', r.slug), { recursive: true });
      await fs.writeFile(path.join(repo, 'films.txt'), (await fs.readFile(path.join(repo, 'films.txt'), 'utf8')).replace(`${r.slug}\n`, ''));
      return { message: r.message, brief, slug: r.slug };
    };
    const before = await make();
    const { universesRoot } = await import('../src/server/library/universes');
    await fs.mkdir(path.join(universesRoot(), 'sunny-bakery'), { recursive: true });
    await fs.writeFile(path.join(universesRoot(), 'sunny-bakery', 'universe.json'), JSON.stringify({ format: 1, id: 'sunny-bakery', name: 'Sunny Bakery', style: 'cute' }));
    assert.deepEqual(await make(), before);
    assert.ok(before.brief.includes('\n- Project: Sunny Bakery\n') && !/universe/i.test(before.message.replaceAll(root, '').replaceAll(path.resolve('.'), '')));
  });

  // the dry-run Almas finish writing (at most 5 s) before the folder goes
  const { allAlmas } = await import('../src/server/claude/process');
  for (const t0 = Date.now(); allAlmas().some((a) => a.busy) && Date.now() - t0 < 5000;) await new Promise((r) => setTimeout(r, 20));
  await fs.rm(root, { recursive: true, force: true, maxRetries: 5 });
  console.log(`\n${n} checks passed`);
  process.exit(0);
})().catch((e) => { console.error(e); process.exit(1); });
