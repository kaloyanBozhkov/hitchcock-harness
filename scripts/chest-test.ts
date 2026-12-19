// npm run chest:test
// The chest (scripts/chest.ts, src/server/chest/): pages read from a flow folder and an app folder, the
// three print levels and their order, names by prefix and by name, ambiguity, --model, --json, --check's findings, the
// film's log line with --film (and none without), a refused write under the read-only guard, the cache file, and the
// front matter's edge cases; the `uses` sections pulled in (tool and drawer views, --check, --json, --no-uses, --full,
// the path form, CRLF notes). All in a temp folder (deleted after): never a real flow folder, the real setting or a real film.
import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { parsePage, splitFrontMatter } from '../src/server/chest/pages';
import { buildChest, chestSources, repoPaths, wikiTargets } from '../src/server/chest/build';
import { findBy, wrap } from '../src/server/chest/print';
import { resolveUses, sectionOf } from '../src/server/chest/uses';

const REPO = path.join(__dirname, '..');
const root = realpathSync(mkdtempSync(path.join(os.tmpdir(), 'chest-test-')));
const FLOW = path.join(root, 'Film Flow v9.9 (2026-12-19)');
const APP = path.join(root, 'app-chest');
const HDIR = path.join(root, 'harness');
const FILMS = path.join(root, 'film-repo');
const FILM = path.join(FILMS, 'assets', 'films', 'scratch-film');
// the uses fixtures: a flow folder, an app folder and a repo of their own, so the main fixtures' counts stay
const UFLOW = path.join(root, 'uses-flow');
const UAPP = path.join(root, 'uses-app');
const UREPO = path.join(root, 'uses-repo');
const REDOS = 'Flow v9.9 - 8 Redos';
const RULES = 'Flow v9.9 - 0 Standing rules';

let checks = 0;
function check(what: string, ok: boolean, got?: unknown): void {
  checks++;
  if (!ok) { console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got).slice(0, 900)}`}`); throw new Error(`failed: ${what}`); }
  console.log(`ok · ${what}`);
}
const put = (file: string, text: string) => { mkdirSync(path.dirname(file), { recursive: true }); writeFileSync(file, text); };
const fm = (lines: string[], body = '## Steps\nDo it.\n') => `---\n${lines.join('\n')}\n---\n${body}`;
const tool = (drawer: string, id: string, name: string, status: string, extra: string[] = [], body?: string) =>
  fm([`chest: ${drawer}`, `tool: ${id}`, `name: ${name}`, 'kind: method', `does: ${name} does its thing`, 'good_for:', `  - Things ${id} is good at`, `status: ${status}`, ...extra], body);

function fixtures(): void {
  // ---- the flow folder (read flat)
  put(path.join(FLOW, 'Flow v9.9 - Index.md'), fm(['tags: [flow]', 'version: 3.5', 'status: live'], '# The index\n'));
  put(path.join(FLOW, 'Broken note.md'), '---\ntitle: a: b\n---\nnot a chest page\n');
  put(path.join(FLOW, 'Flow v9.9 - Retake.md'), fm(['chest_drawer: retake', 'name: Retake', 'when: The user asks to redo a shot', 'order: 60', 'default: continue-4s'],
    'Retake rules: see [[Flow v9.9 - Index]] and [[Flow v9.9 - Index#Spend|the spend]], not [[No such note]].\n'));
  put(path.join(FLOW, 'Flow v9.9 - Rehearse.md'), fm(['chest_drawer: rehearse', 'name: Rehearse', 'when: The user asks to rehearse', 'order: 60'], ''));
  put(path.join(FLOW, 'Wrong default.md'), fm(['chest_drawer: wrongdef', 'name: Wrong default', 'when: Never', 'order: 70', 'default: nothing-here'], ''));
  put(path.join(FLOW, 'Late.md'), fm(['chest_drawer: late', 'name: Late', 'when: Last of all'], ''));
  put(path.join(FLOW, 'late-one.md'), tool('late', 'one', 'The one', 'untried'));
  put(path.join(FLOW, 'wrongdef-one.md'), tool('wrongdef', 'only', 'Only tool', 'proven'));
  // retake's tools, one of each status; continue-4s in Windows line ends with a quoted colon and an inline list
  put(path.join(FLOW, 'continue.md'), [
    '---', 'chest: retake', 'tool: continue-4s', 'name: Continue from the last 4 seconds', 'kind: method',
    'does: "Remakes a shot: from the 4 seconds before it"', 'good_for:', '  - A shot whose acting is wrong', 'not_for: [A single wrong word, A new scene]',
    'cost: About 15 credits', 'go: A redo go', 'status: proven', "seen_on: 'Seedance 2.5, a film: Dec 2026'", 'models: [seedance-2.5]', '---',
    '## Steps', 'Step one.', '', '## Evidence', 'Seen.', ''].join('\r\n'));
  put(path.join(FLOW, 'word-fix.md'), tool('retake', 'word-fix', 'Fix one word', 'default'));
  put(path.join(FLOW, 'lip.md'), tool('retake', 'lip-sync', 'Lip sync', 'proven'));
  put(path.join(FLOW, 'a-proven.md'), tool('retake', 'a-proven', 'A proven way', 'proven'));
  put(path.join(FLOW, 'try.md'), tool('retake', 'try-new', 'Try new', 'tried'));
  put(path.join(FLOW, 'guide.md'), tool('retake', 'guide-way', 'Guide way', 'from-guide', ['models: [kling-3]']));
  put(path.join(FLOW, 'old.md'), tool('retake', 'old-way', 'Old way', 'untried'));
  // the problems
  put(path.join(FLOW, 'bad-missing.md'), fm(['chest: retake', 'tool: bad-missing', 'name: No does', 'kind: method', 'good_for: [x]', 'status: proven']));
  put(path.join(FLOW, 'bad-kind.md'), tool('retake', 'bad-kind', 'Bad kind', 'proven').replace('kind: method', 'kind: wizard'));
  put(path.join(FLOW, 'bad-status.md'), tool('retake', 'bad-status', 'Bad status', 'great'));
  put(path.join(FLOW, 'bad-goodfor.md'), fm(['chest: retake', 'tool: bad-goodfor', 'name: No good for', 'kind: method', 'does: x', 'status: proven']));
  put(path.join(FLOW, 'dup.md'), tool('retake', 'continue-4s', 'A second continue', 'proven'));
  put(path.join(FLOW, 'ghost.md'), tool('ghost', 'boo', 'Boo', 'proven'));
  put(path.join(FLOW, 'broken-yaml.md'), '---\nchest: retake\ntool: broken\ndoes: a: b\n---\nbody\n');
  put(path.join(FLOW, 'sub', 'nested.md'), tool('retake', 'nested', 'Nested', 'proven')); // not read: the flow folder is flat
  // ---- the app folder (read with its subfolders)
  put(path.join(APP, 'README.md'), '# The chest\n\nNo front matter: not a page. `scripts/not-there.ts`\n');
  put(path.join(APP, 'edit', 'drawer.md'), fm(['chest_drawer: edit', 'name: Timeline edit', 'when: The user asks to change the cut', 'order: 10', 'default: take'], 'Edit rules: `recipes/edit.md`.\n'));
  put(path.join(APP, 'edit', 'take.md'), fm(['chest: edit', 'tool: take', 'name: The take tool', 'kind: script', 'does: Puts a take in', 'good_for:', '  - A later take', 'status: proven'],
    '## Steps\n`npx tsx scripts/take-tool.ts --film x`, not `scripts/no-such-tool.ts`.\n\n```sh\ncd ~/code/hitchcock-harness && npx tsx scripts/take-tool.ts\n```\n'));
  mkdirSync(FILM, { recursive: true });
}

const words = (n: number, w = 'word') => Array.from({ length: n }, (_, i) => `${w}${i}`).join(' ');
function usesFixtures(): void {
  // the Redos note in Windows line ends, with front matter
  put(path.join(UFLOW, `${REDOS}.md`), ['---', 'tags: [flow]', 'status: live', '---', '# Redos', 'Intro, not pulled.', '',
    '## The build: frames from the film', '', 'Build text line.', '', '```md', '## not a heading (in code)', '```', '### Sub step', 'Sub text.', '',
    '## Next section', 'Next text.', ''].join('\r\n'));
  put(path.join(UFLOW, `${RULES}.md`), ['# Spending', 'Spend rule.', '', '# Other', '## A redo the user asked for', 'Redo rule.', '## Why it holds?', 'Because.',
    '## Twice', 'first twice', '## Twice', 'second twice', '## Big', words(700), '## Mid one', words(550, 'a'), '## Mid two', words(550, 'b'), '## Mid three', words(550, 'c'), ''].join('\n'));
  put(path.join(UFLOW, 'Redo drawer.md'), fm(['chest_drawer: redo', 'name: Redo', 'when: A redo', 'uses:', `  - "${RULES}#spending"`], 'Drawer rules.\n'));
  put(path.join(UFLOW, 'pull.md'), tool('redo', 'pull', 'Pull', 'proven', ['uses:', `  - "${REDOS}#  the BUILD: frames from the film.  "`, `  - "${RULES}#A redo the user asked for"`, `  - "${RULES}#why it holds"`], 'Tool body.\n'));
  put(path.join(UFLOW, 'bad-uses.md'), tool('redo', 'bad-uses', 'Bad uses', 'tried', ['uses:', `  - "${REDOS}"`, '  - "No such note#X"', `  - "${REDOS}#No such heading"`, `  - "${RULES}#Twice"`]));
  put(path.join(UFLOW, 'big.md'), tool('redo', 'big', 'Big', 'tried', ['uses:', `  - "${RULES}#Big"`]));
  put(path.join(UFLOW, 'total.md'), tool('redo', 'total', 'Total', 'tried', ['uses:', `  - "${RULES}#Mid one"`, `  - "${RULES}#Mid two"`, `  - "${RULES}#Mid three"`]));
  put(path.join(UFLOW, 'plain.md'), tool('redo', 'plain', 'Plain', 'untried'));
  // an app page pulls in a flow note by its name
  put(path.join(UAPP, 'd.md'), fm(['chest_drawer: appd', 'name: App drawer', 'when: App work'], ''));
  put(path.join(UAPP, 't.md'), tool('appd', 'app-pull', 'App pull', 'proven', ['uses:', `  - "${REDOS}#Next section"`]));
  // a repo for the path form
  put(path.join(UREPO, 'recipes', 'edit.md'), '# Edit\n## The one rule\nOne drop, one undo.\n## After\nx\n');
}

const ENV = { ...process.env, HARNESS_FLOW_DIR: FLOW, HARNESS_CHEST_DIR: APP, HARNESS_DIR: HDIR, HARNESS_FILM_REPO: FILMS, HARNESS_OTHER_REPOS: '', };
delete (ENV as Record<string, string | undefined>).NODE_OPTIONS;
function run(args: string[], extra: Record<string, string> = {}): { out: string; err: string; code: number } {
  const r = spawnSync(path.join(REPO, 'node_modules', '.bin', 'tsx'), ['scripts/chest.ts', ...args], { cwd: REPO, env: { ...ENV, ...extra }, encoding: 'utf8' });
  return { out: r.stdout, err: r.stderr, code: r.status ?? -1 };
}
const logLines = () => (existsSync(path.join(FILM, 'harness', 'chest-log.jsonl')) ? readFileSync(path.join(FILM, 'harness', 'chest-log.jsonl'), 'utf8').trim().split('\n').filter(Boolean).map((l) => JSON.parse(l)) : []);

function unit(): void {
  // ---- front matter edge cases
  const crlf = parsePage('/x.md', '﻿---\r\nchest: retake\r\ntool: t\r\nname: "A: name"\r\nkind: script\r\ndoes: \'Does: this\'\r\ngood_for: one thing\r\nneeds:\r\n  - a\r\n  - "b: c"\r\nmodels: [seedance-2.5, kling-3]\r\nstatus: untried\r\nseen_on: 2026-12-19\r\n---\r\n\r\n## Steps\r\nx\r\n', 'flow');
  check('front matter: BOM, Windows line ends, quoted colons, a scalar good_for, block and inline lists, a date',
    !!crlf.tool && crlf.tool.name === 'A: name' && crlf.tool.does === 'Does: this' && crlf.tool.good_for.join('|') === 'one thing'
    && crlf.tool.needs.join('|') === 'a|b: c' && crlf.tool.models!.join('|') === 'seedance-2.5|kling-3' && crlf.tool.seen_on === '2026-12-19' && crlf.tool.body === '## Steps\nx', crlf);
  check('a non-chest note (status: live, tags, version) is no chest page and has no problems',
    (() => { const p = parsePage('/n.md', fm(['tags: [a]', 'status: live', 'version: 3.5']), 'flow'); return !p.chest && !p.problems.length; })());
  check('a note with chest: but no tool: is not a page', !parsePage('/n.md', fm(['chest: retake']), 'flow').chest);
  check('a note whose YAML does not parse and does not say chest is ignored', (() => { const p = parsePage('/n.md', '---\ntitle: a: b\n---\n', 'flow'); return !p.chest && !p.problems.length; })());
  check('a note with no front matter, or an empty one', !parsePage('/n.md', '# hi\n', 'flow').chest && splitFrontMatter('---\n---\nbody').body === 'body');
  check('a drawer id that is not an id is a problem', parsePage('/d.md', fm(['chest_drawer: Re Take', 'name: x', 'when: y']), 'flow').problems.some((p) => /is not an id/.test(p.reason)));
  check('both a drawer and a tool is a problem', parsePage('/d.md', fm(['chest_drawer: a', 'chest: a', 'tool: b', 'name: x', 'when: y']), 'flow').problems.some((p) => /both/.test(p.reason)));
  // ---- links and paths in a body
  check('wiki links: aliases and headings stripped, embeds and pdfs skipped, a version number is not an extension',
    wikiTargets('[[A|b]] [[B#h]] ![[pic.png]] [[f.pdf]] [[Film Flow v3.5]] [[#local]]').join('|') === 'A|B|Film Flow v3.5', wikiTargets('[[A|b]] [[B#h]] ![[pic.png]] [[f.pdf]] [[Film Flow v3.5]] [[#local]]'));
  check('repo paths: inline spans and fenced code, after a space or the repo name, punctuation stripped',
    repoPaths('`scripts/a.ts` and `npx tsx scripts/b.ts --x`, `~/code/hitchcock-harness/recipes/c.md`. `tools/scripts/d.py`\n```\nrun scripts/e.ts;\n```\n').sort().join('|') === 'recipes/c.md|scripts/a.ts|scripts/b.ts|scripts/e.ts');
  // ---- names
  const items = [{ id: 'retake', name: 'Retake' }, { id: 'rehearse', name: 'Rehearse' }, { id: 'edit', name: 'Timeline edit' }];
  check('findBy: exact id, case ignored; a unique prefix; a name; a word inside the name; ambiguity; none',
    (findBy(items, 'RETAKE') as { item: { id: string } }).item?.id === 'retake' && (findBy(items, 'ret') as { item: { id: string } }).item?.id === 'retake'
    && (findBy(items, 'timeline') as { item: { id: string } }).item?.id === 'edit' && (findBy(items, 'line ed') as { item: { id: string } }).item?.id === 'edit'
    && (() => { const f = findBy(items, 're'); return !f.ok && f.why === 'ambiguous' && f.candidates.length === 2; })()
    && (() => { const f = findBy(items, 'zzz'); return !f.ok && f.why === 'unknown' && f.candidates.length === 3; })());
  check('wrap: at most 100 columns, the rest indented', wrap(`x · ${'word '.repeat(40)}`).split('\n').every((l, i) => l.length <= 100 && (i === 0 || l.startsWith('  '))));
  // ---- the build in process
  const c = buildChest(chestSources(FLOW, APP), { flowDir: FLOW, repoRoot: REPO });
  check('the build: the flow folder flat (sub/ not read), the app folder with its subfolders; README ignored',
    c.sources.length === 2 && c.drawers.every((d) => d.tools.every((t) => t.id !== 'nested')) && c.sources[1].pages === 2, c.sources);
}

function cli(): void {
  // ---- level 1
  const l1 = run([]);
  const lines = l1.out.trim().split('\n');
  const dl = lines.filter((l) => / · /.test(l)).map((l) => l.split(' · ')[0]);
  check('chest: exit 0, the drawers by order then name (edit 10, Rehearse 60, Retake 60, wrongdef 70, late none)', l1.code === 0 && dl.join(',') === 'edit,rehearse,retake,wrongdef,late', l1);
  check('chest: each drawer as "<id> · <name>: <when> (n tools)"', l1.out.includes('retake · Retake: The user asks to redo a shot (7 tools)') && l1.out.includes('rehearse · Rehearse: The user asks to rehearse (0 tools)') && l1.out.includes('edit · Timeline edit: The user asks to change the cut (1 tool)'), l1.out);
  check('chest: one intro line first, how to open a drawer, then the problems line', lines[0].startsWith('The chest:') && l1.out.includes('Open a drawer: npm run chest -- <drawer>') && lines[lines.length - 1] === '11 chest pages have problems: run chest --check', lines);
  check('chest: no line over 100 columns, no colour codes', lines.every((l) => l.length <= 100) && !l1.out.includes('\x1b['));
  check('without --film nothing is logged', logLines().length === 0);
  check('the cache: <HARNESS_DIR>/chest.json with drawers, tools, sources and problems', (() => {
    const j = JSON.parse(readFileSync(path.join(HDIR, 'chest.json'), 'utf8'));
    return j.drawers.length === 5 && j.drawers.find((d: { id: string }) => d.id === 'retake').tools.length === 7 && j.sources.length === 2 && j.problems.length >= 11 && typeof j.builtAt === 'string';
  })());

  // ---- level 2
  const l2 = run(['ret']);
  const heads = l2.out.split('\n').filter((l) => /^\S+ · .*\[[^\]]+\]$/.test(l));
  check('drawer by prefix: its name, when and body, then the tools, default first, then proven (by name), tried, from-guide, untried',
    l2.code === 0 && l2.out.startsWith('Drawer retake · Retake\nWhen: The user asks to redo a shot\n\nRetake rules: see') && heads.join('\n') === [
      'continue-4s · Continue from the last 4 seconds [DEFAULT]', 'word-fix · Fix one word [default]', 'a-proven · A proven way [proven]', 'lip-sync · Lip sync [proven]',
      'try-new · Try new [tried]', 'guide-way · Guide way [from-guide]', 'old-way · Old way [untried]'].join('\n'), heads);
  check('drawer: only does and good for under a tool (no not for, no cost)', l2.out.includes('continue-4s · Continue from the last 4 seconds [DEFAULT]\n  does: Remakes a shot: from the 4 seconds before it\n  good for: A shot whose acting is wrong\nword-fix') && !l2.out.includes('  not for:') && !l2.out.includes('  cost:'), l2.out);
  const full = run(['ret', '--full']);
  check('drawer --full: does, good for, not for and cost under a tool, only those present', full.code === 0 && full.out.includes('continue-4s · Continue from the last 4 seconds [DEFAULT]\n  does: Remakes a shot: from the 4 seconds before it\n  good for: A shot whose acting is wrong\n  not for: A single wrong word; A new scene\n  cost: About 15 credits\nword-fix'), full.out);
  check('drawer: ends with how to open a tool, then the problems line', /Open a tool: npm run chest -- retake <tool>\n11 chest pages have problems: run chest --check\n$/.test(l2.out), l2.out.slice(-200));
  const m = run(['Retake', '--model', 'seedance-2.5']);
  const after = m.out.split("Not for this film's model (seedance-2.5):")[1] ?? '';
  check('--model: the tools whose models exclude it listed last under "Not for this film\'s model"', m.code === 0 && after.includes('guide-way · Guide way') && !m.out.split('Not for')[0].includes('guide-way ·') && m.out.includes('Tools (7, 6 for seedance-2.5):'), m.out);
  check('--model of another: continue-4s (seedance only) goes last', run(['retake', '--model', 'kling-3']).out.split("Not for this film's model")[1]?.includes('continue-4s ·'));

  // ---- level 3
  const l3 = run(['retake', 'cont']);
  check('tool by prefix: its fields as lines, the body as written, then its file',
    l3.code === 0 && l3.out.startsWith('Tool continue-4s · Continue from the last 4 seconds\nDrawer: retake · Retake\nKind: method\nStatus: proven (the drawer\'s default)\nDoes: Remakes a shot: from the 4 seconds before it\nGood for:\n  - A shot whose acting is wrong\nNot for:\n  - A single wrong word\n  - A new scene\nCost: About 15 credits\nGo: A redo go\nSeen on: Seedance 2.5, a film: Dec 2026\nModels: seedance-2.5\nThe drawer\'s common rules: npm run chest -- retake\n\n## Steps\nStep one.\n\n## Evidence\nSeen.\n\nPage: ' + path.join(FLOW, 'continue.md')), l3.out);
  check('tool by its name, case ignored', run(['retake', 'lip SYNC']).out.startsWith('Tool lip-sync · Lip sync'));
  const amb = run(['retake', 'way']);
  check('an ambiguous tool: exit 1, the candidates', amb.code === 1 && amb.out.startsWith('"way" fits more than one tool in drawer retake:') && amb.out.includes('  guide-way · Guide way') && amb.out.includes('  old-way · Old way'), amb);
  const unk = run(['nope']);
  check('an unknown drawer: exit 1, every drawer listed', unk.code === 1 && unk.out.startsWith('No drawer "nope". The drawers:') && unk.out.includes('  late · Late'), unk);
  check('an ambiguous drawer: exit 1', run(['re']).code === 1);
  check('bad usage: exit 2', run(['--bogus']).code === 2 && run(['--model']).code === 2);

  // ---- --json
  const j1 = JSON.parse(run(['--json']).out);
  check('--json chest: the drawers in order with their tool counts', j1.level === 'chest' && j1.drawers.map((d: { id: string }) => d.id).join(',') === 'edit,rehearse,retake,wrongdef,late' && j1.drawers[2].tools === 7 && j1.pagesWithProblems === 11, j1);
  const j2 = JSON.parse(run(['retake', '--model', 'seedance-2.5', '--json']).out);
  check('--json drawer with --model: tools in order, notForModel apart, default marked', j2.level === 'drawer' && j2.tools[0].id === 'continue-4s' && j2.tools[0].default === true && j2.tools.length === 6 && j2.notForModel.map((t: { id: string }) => t.id).join() === 'guide-way', j2);
  const j3 = JSON.parse(run(['retake', 'continue-4s', '--json']).out);
  check('--json tool: its fields, body and file', j3.level === 'tool' && j3.tool.body.startsWith('## Steps') && j3.tool.file === path.join(FLOW, 'continue.md') && j3.tool.not_for.length === 2);

  // ---- --check
  const ck = run(['--check']);
  const want: [string, RegExp][] = [
    ['bad-missing.md', /missing required field does/], ['bad-kind.md', /unknown kind "wizard"/], ['bad-status.md', /unknown status "great"/],
    ['bad-goodfor.md', /missing required field good_for/], ['dup.md', /duplicate tool id "continue-4s" in drawer "retake"/], ['ghost.md', /its drawer "ghost" has no drawer page/],
    ['broken-yaml.md', /front matter does not parse/], ['Wrong default.md', /default "nothing-here" names no tool/], ['Flow v9.9 - Rehearse.md', /the drawer has no tools/],
    ['Flow v9.9 - Retake.md', /\[\[No such note\]\] resolves to no note/], [path.join('edit', 'take.md'), /`scripts\/no-such-tool.ts` is not in the harness repo/],
  ];
  const blocks = ck.out.split('\n');
  const reasonsOf = (file: string) => { const i = blocks.findIndex((l) => l.endsWith(file) && path.isAbsolute(l)); const out: string[] = []; for (let k = i + 1; i >= 0 && k < blocks.length && blocks[k].startsWith('  '); k++) out.push(blocks[k]); return out.join('\n'); };
  check('--check: exit 1, each problem with its file and reason', ck.code === 1 && want.every(([f, re]) => re.test(reasonsOf(f))), { out: ck.out, miss: want.filter(([f, re]) => !re.test(reasonsOf(f))).map(([f]) => f) });
  check('--check: the good links and paths are not reported, nor the non-chest notes', !/Flow v9.9 - Index\]\]/.test(ck.out) && !ck.out.includes('take-tool.ts') && !ck.out.includes('recipes/edit.md') && !ck.out.includes('Broken note') && !ck.out.includes('README') && !ck.out.includes('nested'), ck.out);
  check('--check: 11 problems in 11 pages', ck.out.includes('11 problems in 11 pages:'), ck.out);
  const cj = JSON.parse(run(['--check', '--json']).out);
  check('--check --json: the problems as data', cj.level === 'check' && cj.problems.length === 11 && cj.problems.every((p: { file: string; reason: string }) => path.isAbsolute(p.file) && p.reason));

  // ---- --film
  const f1 = run(['retake', 'cont', '--film', 'scratch-film']);
  const ll = logLines();
  check('--film: the page printed and one line {at, drawer, tool} in the film\'s harness/chest-log.jsonl', f1.code === 0 && f1.out.startsWith('Tool continue-4s') && ll.length === 1 && ll[0].drawer === 'retake' && ll[0].tool === 'continue-4s' && !Number.isNaN(Date.parse(ll[0].at)), { f1, ll });
  run(['retake', '--film', 'scratch-film']);
  run(['--film', 'scratch-film']);
  run(['retake', 'cont']);
  run(['nope', '--film', 'scratch-film']);
  const l4 = logLines();
  check('--film on a drawer: tool null; on the chest: both null; without --film or on an unknown name: no line', l4.length === 3 && l4[1].drawer === 'retake' && l4[1].tool === null && l4[2].drawer === null && l4[2].tool === null, l4);
  const nf = run(['retake', '--film', 'no-such-film']);
  check('--film of a film that is not there: printed anyway, exit 0, "not logged"', nf.code === 0 && nf.out.startsWith('Drawer retake') && nf.out.includes('(not logged: no film folder no-such-film'), nf);
}

function uses(): void {
  // ---- in process: the section, the path form
  const s1 = sectionOf('# A\r\n## B\r\n\r\nb text\r\n### C\r\nc text\r\n## D\r\nd\r\n', 'b');
  check('sectionOf: CRLF, heading line dropped, sub-heading kept, ends at the same level', !!s1 && s1.heading === 'B' && s1.text === 'b text\n### C\nc text' && s1.count === 1, s1);
  check('sectionOf: a level-3 section ends at a higher heading; closing #s and case ignored', sectionOf('### C ###\nc\n## D\n', 'c')?.text === 'c' && sectionOf('# X\nx\n', 'nope') === undefined);
  const rp = resolveUses(path.join(UAPP, 't.md'), ['recipes/edit.md#the one rule', 'recipes/none.md#X', '../outside.md#X'], { flowDir: UFLOW, repoRoot: UREPO, read: (f) => readFileSync(f, 'utf8') });
  check('the path form: recipes/edit.md#Heading resolved from the repo root; a missing file and a path outside the repo are problems',
    rp.uses[0].text === 'One drop, one undo.' && rp.uses[0].file === path.join(UREPO, 'recipes', 'edit.md') && rp.uses[0].heading === 'The one rule'
    && /no file "recipes\/none.md" in the harness repo/.test(rp.uses[1].problem ?? '') && /outside the harness repo/.test(rp.uses[2].problem ?? '') && rp.problems.length === 2, rp);

  const UENV = { HARNESS_FLOW_DIR: UFLOW, HARNESS_CHEST_DIR: UAPP };
  // ---- the tool view
  const t = run(['redo', 'pull'], UENV);
  const body = t.out.split('Tool body.\n\n')[1] ?? '';
  check('tool view: the pointer line to the drawer after the fields', t.code === 0 && t.out.includes('Good for:\n  - Things pull is good at\nThe drawer\'s common rules: npm run chest -- redo\n\nTool body.'), t.out);
  check('tool view: after the body, one block per reference in order (case, spaces and a trailing dot ignored), heading as the note writes it, its line dropped, sub-headings and code kept, the section ending at the next same-level heading, then the Page line',
    body.startsWith([`--- Pulled in from ${REDOS} › The build: frames from the film ---`, 'Build text line.', '', '```md', '## not a heading (in code)', '```', '### Sub step', 'Sub text.', '--- end ---', '',
      `--- Pulled in from ${RULES} › A redo the user asked for ---`, 'Redo rule.', '--- end ---', '',
      `--- Pulled in from ${RULES} › Why it holds? ---`, 'Because.', '--- end ---', '', `Page: ${path.join(UFLOW, 'pull.md')}`].join('\n')), body);
  check('tool view: the drawer\'s own uses are not printed', !t.out.includes('Spend rule.') && !t.out.includes('Intro, not pulled.') && !t.out.includes('Next text.'));
  const nu = run(['redo', 'pull', '--no-uses'], UENV);
  check('--no-uses: the tool view without its blocks', nu.code === 0 && !nu.out.includes('--- Pulled in') && nu.out.includes('Tool body.\n\nPage: '), nu.out);
  const ap = run(['appd', 'app-pull'], UENV);
  check('an app page pulls in a flow note by its name', ap.out.includes(`--- Pulled in from ${REDOS} › Next section ---\nNext text.\n--- end ---`), ap.out);
  check('an unresolved reference: one line why, the rest printed', run(['redo', 'bad-uses'], UENV).out.includes('--- Not pulled in: No such note#X (no note "No such note"'));

  // ---- the drawer view
  const d = run(['redo'], UENV);
  check('drawer view: its own uses after its body and before the tools list (a level-1 section ends at the next level 1)',
    d.code === 0 && d.out.includes(`Drawer rules.\n\n--- Pulled in from ${RULES} › Spending ---\nSpend rule.\n--- end ---\n\nTools (`) && !d.out.includes('Redo rule.'), d.out);
  check('drawer --no-uses: no block', !run(['redo', '--no-uses'], UENV).out.includes('--- Pulled in'));

  // ---- --check
  const ck = run(['--check'], UENV);
  const want: [string, RegExp][] = [
    ['bad-uses.md', new RegExp(`uses "${REDOS}": names no section \\(no #<heading>\\)`)],
    ['bad-uses.md', /uses "No such note#X": no note "No such note" in the flow folder/],
    ['bad-uses.md', new RegExp(`uses "${REDOS}#No such heading": no heading "No such heading" in `)],
    ['bad-uses.md', new RegExp(`uses "${RULES}#Twice": heading is not unique`)],
    ['big.md', new RegExp(`uses "${RULES}#Big": pulls in 700 words: the section is too long to pull whole; give it sub-headings`)],
    ['total.md', /uses: the pulled-in sections total 1650 words, over 1,500/],
  ];
  const lines = ck.out.split('\n');
  const reasonsOf = (file: string) => { const i = lines.findIndex((l) => l === path.join(UFLOW, file)); const out: string[] = []; for (let k = i + 1; i >= 0 && k < lines.length && lines[k].startsWith('  '); k++) out.push(lines[k]); return out.join(' ').replace(/\s+/g, ' '); };
  check('--check: every uses problem with its page file and reference', ck.code === 1 && want.every(([f, re]) => re.test(reasonsOf(f))), { out: ck.out, miss: want.filter(([f, re]) => !re.test(reasonsOf(f))).map(([f, re]) => `${f} ${re}`) });
  check('--check: the good references and a 550-word section are not problems', !reasonsOf('pull.md') && !reasonsOf('t.md') && !reasonsOf('Redo drawer.md') && !/Mid one": pulls/.test(ck.out) && ck.out.includes('6 problems in 3 pages:'), ck.out);
  const big = run(['redo', 'big'], UENV);
  check('a section over the limit is still printed whole', big.code === 0 && big.out.includes('word699\n--- end ---'));

  // ---- --json
  const j = JSON.parse(run(['redo', 'bad-uses', '--json'], UENV).out);
  const u = j.tool.uses;
  check('--json tool: uses [{ref, note, heading, file, words, text}]; text left out and a problem when unresolved; the non-unique one has both',
    u.length === 4 && u[0].ref === REDOS && u[0].text === undefined && /names no section/.test(u[0].problem) && u[1].note === 'No such note' && u[1].heading === 'X' && u[1].text === undefined
    && u[2].file === path.join(UFLOW, `${REDOS}.md`) && u[2].text === undefined && /no heading/.test(u[2].problem)
    && u[3].text === 'first twice' && u[3].words === 2 && u[3].file === path.join(UFLOW, `${RULES}.md`) && /not unique/.test(u[3].problem), u);
  const jp = JSON.parse(run(['redo', 'pull', '--json'], UENV).out);
  check('--json tool: resolved uses with every field, in order', jp.tool.uses.map((x: { heading: string }) => x.heading).join('|') === 'The build: frames from the film|A redo the user asked for|Why it holds?'
    && jp.tool.uses.every((x: Record<string, unknown>) => typeof x.ref === 'string' && typeof x.note === 'string' && typeof x.file === 'string' && typeof x.words === 'number' && typeof x.text === 'string' && !('problem' in x)), jp.tool.uses);
  const jd = JSON.parse(run(['redo', '--json'], UENV).out);
  check('--json drawer: the drawer carries its uses, a tool without uses an empty list', jd.drawer.uses.length === 1 && jd.drawer.uses[0].text === 'Spend rule.' && jd.tools.find((x: { id: string }) => x.id === 'plain').uses.length === 0, jd.drawer);
  check('bad usage still: an unknown flag is exit 2', run(['--nouses'], UENV).code === 2);
}

try {
  fixtures();
  usesFixtures();
  unit();
  cli();
  uses();
  console.log(`\nchest: all ${checks} checks passed`);
} catch (e) {
  console.log(`\nchest: ${checks - 1} passed, then: ${(e as Error).message}`);
  process.exitCode = 1;
} finally {
  rmSync(root, { recursive: true, force: true });
}
