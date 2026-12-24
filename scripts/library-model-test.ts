// npx tsx scripts/library-model-test.ts
// Library models (src/server/library/models.ts with studio/tools/blender/model.py) on a temp library: a model made
// through model.py new, next and hand-in, the owner's notes making v2 beside v1 and the owner's approval of v2, read
// back with its status, versions and approved version; notes while a round is open, an unhanded or twice-approved
// version refused; hand-in refused without the version's review sheet, --no-sheet's reason kept; notes after the approval making v3 while v2 stays approved; an older version approved later (the
// latest approval made counts) and a version approved again after going back; one writer at a time, model.py and the
// app sharing meta.json.lock; a meta.json changed under a write refused with nothing written; files only from v<N>/
// and source/; modelState and model.py's model_state on one shared fixture; a version published from the model's bench
// (model.py bench and publish, #114) read back as the library's, the bench never listed or served; and the four library
// kinds unchanged.
// Runs the studio's tool with its Python (it fails when there is none); the temp folder is deleted after.
import { spawn, spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { promises, mkdirSync, mkdtempSync, readFileSync, rmSync, symlinkSync, utimesSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { pythonBin } from '../src/server/config';

const root = mkdtempSync(path.join(os.tmpdir(), 'library-model-test-'));
const library = path.join(root, 'library');
process.env.HARNESS_FILM_REPO = path.join(root, 'repo');
process.env.HARNESS_LIBRARY = library;
const STUDIO = path.resolve('studio');
const MODEL = path.join(STUDIO, 'tools', 'blender', 'model.py');
const ID = 'grumpy-baker';
const folder = path.join(library, 'models', ID);

let checks = 0;
function check(what: string, ok: boolean, got?: unknown): void {
  checks++;
  if (!ok) { console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got).slice(0, 600)}`}`); throw new Error(`failed: ${what}`); }
  console.log(`ok · ${what}`);
}

const py = pythonBin();
/** model.py's exit code and output, run from the studio folder with the temp library. */
function run(...args: string[]): { code: number | null; out: string; err: string } {
  const r = spawnSync(py, [MODEL, ...args], { cwd: STUDIO, encoding: 'utf8', env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' } });
  if (r.error) throw new Error(`model.py did not run with ${py} (the studio's Python: HARNESS_PYTHON, studio/.venv or python3 on the PATH): ${r.error.message}`);
  return { code: r.status, out: r.stdout, err: r.stderr };
}

function put(file: string, data: unknown): string {
  mkdirSync(path.dirname(file), { recursive: true });
  writeFileSync(file, typeof data === 'string' ? data : JSON.stringify(data));
  return file;
}

const CC0 = { kind: 'asset', source: 'polyhaven', id: 'chair', url: 'https://polyhaven.com/a/chair', title: 'Chair', licence: 'CC0-1.0' };
const sum = (file: string): string => `sha256:${createHash('sha256').update(readFileSync(file)).digest('hex')}`;
/** A version's review sheet: the index's sums of the two files it was made from, which hand-in wants (review_sheet.py writes it). */
function sheet(dir: string, blend: string): void {
  put(path.join(dir, 'review', 'index.json'), { made_from: { [blend]: sum(path.join(dir, blend)), 'model.json': sum(path.join(dir, 'model.json')) } });
}
/** v<v>/ written: the .blend, a review and its record (built from a library model). */
function made(v: number): void {
  const dir = path.join(folder, `v${v}`);
  put(path.join(dir, `${ID}-model-v${v}.blend`), '');
  put(path.join(dir, 'review', 'turntable.mp4'), 'mp4');
  put(path.join(dir, 'model.json'), { id: ID, name: 'Grumpy baker', version: v, made: '2026-12-21', height: 1.2, style: { id: 'cute', version: 1 },
    provenance: { kind: 'built', base: { ref: 'library:other@v1', provenance: CC0 } } });
  sheet(dir, `${ID}-model-v${v}.blend`);
}

/** One round: the folder model.py next gives, a version written there (with its review), handed in. */
function round(v: number): void {
  const next = run('next', ID);
  check(`next gives v${v}/`, next.code === 0 && next.out.split('\n')[0] === path.join(folder, `v${v}`), next);
  made(v);
  const hand = run('hand-in', ID);
  check(`hand-in v${v}`, hand.code === 0 && hand.out === `handed in: ${ID} v${v}\n`, hand);
}

async function refused(what: string, p: Promise<unknown>, said: string): Promise<void> {
  const e = await p.then(() => undefined, (err: unknown) => err as Error);
  check(`${what}: refused, "${said}"`, e?.constructor.name === 'ModelRefused' && e.message === said, e?.message ?? 'not refused');
}

async function main(): Promise<void> {
  const { addNotes, approveModel, getModel, listModels, modelFile, modelState, ModelRefused } = await import('../src/server/library/models');
  const { listLibrary } = await import('../src/server/library/store');
  const { saveToLibrary } = await import('../src/server/library/save');
  const { Writer } = await import('../src/server/actions/writes');
  const log = path.join(root, 'writes.log');
  const w = (): InstanceType<typeof Writer> => new Writer('library model test', (p) => path.relative(root, p), false, log);

  put(path.join(library, 'faces', 'maren', 'meta.json'), { id: 'maren', kind: 'face', name: 'Maren', film: { slug: 'f', title: 'F' }, status: 'saved',
    dates: { saved: '2026-12-01' }, files: [], tags: [] });
  const before = JSON.stringify(await listLibrary());

  console.log('\n== AC 1: two versions, one approved, read back');
  const created = run('new', ID, '--name', 'Grumpy baker', '--type', 'character', '--style', 'cute', '--asked', 'A grumpy baker, flour on his apron');
  check('model.py new makes the model', created.code === 0 && created.out === `${folder}\n`, created);
  round(1);
  const noted = await addNotes(ID, '  Rounder belly, smaller hat ', w());
  check('notes on v1: round 2, the owner\'s, status draft', noted.status === 'draft' && noted.meta.rounds.length === 2
    && noted.meta.rounds[1].by === 'owner' && noted.meta.rounds[1].asked === 'Rounder belly, smaller hat', noted.meta.rounds);
  round(2);
  await approveModel(ID, 2, w());
  const m = await getModel(ID);
  check('status approved, versions [1, 2] both locked, approved 2, castable, two rounds', !!m && m.status === 'approved'
    && JSON.stringify(m.versions.map((v) => [v.v, v.locked, v.approved])) === '[[1,true,false],[2,true,true]]'
    && m.approved === 2 && JSON.stringify(m.approvedVersions) === '[2]' && m.castable && m.meta.rounds.length === 2, m && { ...m, dir: undefined });
  check('a version lists its files, review/ included, and its record', !!m && JSON.stringify(m.versions[1].files) === JSON.stringify(['grumpy-baker-model-v2.blend', 'model.json', 'review/index.json', 'review/turntable.mp4'])
    && m.versions[1].record?.version === 2, m?.versions[1]);
  check('model.py check agrees', run('check', ID).out === `ok: ${ID} Grumpy baker, 2 versions, approved v2\n`, run('check', ID));
  check('each write is a line of writes.log', readFileSync(log, 'utf8').trim().split('\n').length === 2);

  console.log('\n== AC 2: an approved version never changes');
  await refused('approving v3, not handed in', approveModel(ID, 3, w()), 'v3 is not handed in; only a handed-in version can be approved');
  await refused('approving v2 again', approveModel(ID, 2, w()), 'v2 is the approved version already');
  await refused('empty notes', addNotes(ID, '  ', w()), 'notes are 1 to 4000 characters');
  await addNotes(ID, 'Tidy the hat', w());
  await refused('notes while round 3 is open', addNotes(ID, 'more', w()), 'round 3 is open (v3 is not handed in yet); notes start the next round once it is');
  const next = run('next', ID);
  check('next after the notes makes v3/, not v2/', next.code === 0 && next.out === `${path.join(folder, 'v3')}\nv3, new: v2 is handed in and locked\n`, next);
  const draft = await getModel(ID);
  check('v3 open, status draft, v2 still approved and castable', !!draft && draft.status === 'draft' && draft.open === 3 && draft.approved === 2
    && draft.castable && draft.versions[2].locked === false, draft && { ...draft, versions: undefined });
  const missing = await approveModel('nobody', 1, w()).then(() => undefined, (e: unknown) => e);
  check('no such model: 404', missing instanceof ModelRefused && missing.status === 404, missing);

  console.log('\n== one writer at a time: model.py and the app share meta.json.lock');
  const metaFile = path.join(folder, 'meta.json');
  const lock = `${metaFile}.lock`;
  const shown = path.relative(root, metaFile);
  made(3);
  await (await promises.open(lock, 'wx')).close();                   // as the app's Writer holds it
  const busy = run('hand-in', ID);
  check('model.py hand-in refuses while the app holds the lock', busy.code === 1
    && busy.err === 'refused: meta.json is being written by another writer (meta.json.lock); nothing written, try again\n', busy);
  await refused('the app refuses while the lock stays held', approveModel(ID, 1, w()), `${shown} is being written by another writer (meta.json.lock); nothing written, try again`);
  const stale = (Date.now() - 60000) / 1000;
  utimesSync(lock, stale, stale);
  round(3);
  check('a stale lock (a writer that died) is taken over and let go', JSON.parse(readFileSync(metaFile, 'utf8')).rounds[2].v === 3
    && (await promises.stat(lock).then(() => false, () => true)));
  const holder = spawn(py, ['-c', `import sys, time\nsys.path.insert(0, ${JSON.stringify(path.dirname(MODEL))})\nimport schema\n`
    + `with schema.locked(${JSON.stringify(metaFile)}):\n    print('held', flush=True)\n    time.sleep(0.5)\n`], { env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' } });
  const gone = new Promise((r) => holder.once('exit', r));
  await new Promise((r) => holder.stdout.once('data', r));
  const t0 = Date.now();

  console.log('\n== an older version approved later (the latest approval made counts)');
  const older = await approveModel(ID, 1, w());
  check('the app waited for model.py\'s lock, then wrote', Date.now() - t0 >= 200 && (await gone, true), Date.now() - t0);
  check('v3 in review, v1 approved after v2: approved 1, approvedVersions [1, 2]', older.status === 'in review' && older.approved === 1
    && JSON.stringify(older.approvedVersions) === '[1,2]', { ...older, versions: undefined });
  check('model.py check agrees', run('check', ID).out === `ok: ${ID} Grumpy baker, 3 versions, in review, approved v1\n`, run('check', ID));
  await approveModel(ID, 3, w());
  await approveModel(ID, 2, w());
  const back = await approveModel(ID, 3, w());
  check('v3, v2, then v3 again: approved 3, status approved', back.approved === 3 && back.status === 'approved'
    && JSON.stringify(back.approvedVersions) === '[1,2,3]', { ...back, versions: undefined });
  await refused('approving v3 while it is the approved version', approveModel(ID, 3, w()), 'v3 is the approved version already');
  check('model.py check agrees', run('check', ID).out === `ok: ${ID} Grumpy baker, 3 versions, approved v3\n`, run('check', ID));

  console.log('\n== files of a model');
  const outside = put(path.join(root, 'secret.txt'), 'secret');
  symlinkSync(outside, path.join(folder, 'v2', 'review', 'leak.txt'));
  put(path.join(folder, 'source', 'baker.glb'), 'glb');
  for (const rel of ['../x', path.join(folder, 'v2', 'model.json'), 'v2/review/leak.txt', 'meta.json', 'v2/../meta.json', 'v2', 'notes/x'])
    check(`modelFile ${rel}: undefined`, (await modelFile(ID, rel)) === undefined);
  check('modelFile v2/review/turntable.mp4 resolves', (await modelFile(ID, 'v2/review/turntable.mp4')) === path.join(folder, 'v2', 'review', 'turntable.mp4'));
  check('modelFile source/baker.glb resolves', (await modelFile(ID, 'source/baker.glb')) === path.join(folder, 'source', 'baker.glb'));

  console.log('\n== a meta.json changed under a write');
  const fsp = promises as { readFile: typeof promises.readFile };     // models.ts reads through this object
  const read = fsp.readFile;
  let reads = 0;
  fsp.readFile = (async (...args: Parameters<typeof read>) => {
    if (String(args[0]) === metaFile && ++reads === 2) writeFileSync(metaFile, readFileSync(metaFile, 'utf8').replace('"Grumpy baker"', '"Grumpier baker"'));
    return read(...args);
  }) as typeof read;
  try {
    await refused('approving v1 while meta.json changes', approveModel(ID, 1, w()), `${shown} changed while the harness was writing to it; nothing written`);
  } finally {
    fsp.readFile = read;
  }
  const after = JSON.parse(readFileSync(metaFile, 'utf8')) as { name: string; approvals: unknown[] };
  check('nothing written: the other writer\'s change stays, no new approval, no lock or temp file left', after.name === 'Grumpier baker'
    && after.approvals.length === 5 && (await promises.readdir(folder)).every((n) => n === 'meta.json' || !n.startsWith('meta.json')), after);
  const dry = new Writer('dry', (p) => p, true, log);
  await approveModel(ID, 1, dry);
  check('a dry-run Writer records the approval and writes nothing', dry.records.length === 1 && JSON.parse(readFileSync(metaFile, 'utf8')).approvals.length === 5);
  const kept = readFileSync(metaFile, 'utf8');
  writeFileSync(metaFile, kept.replace(/"n": 2,/, '"n": 2.5,'));
  await refused('a meta.json with a broken round is not written on', addNotes(ID, 'x', w()), `${ID}'s meta.json has problems; nothing written (studio/tools/blender/model.py check ${ID} names them)`);
  writeFileSync(metaFile, kept);

  console.log('\n== the derived state: one fixture, both languages');
  const fixture = JSON.parse(readFileSync(path.join(STUDIO, 'tools', 'blender', 'fixtures', 'model-states.json'), 'utf8')) as { rows: { name: string; meta: Parameters<typeof modelState>[0]; versions: number[]; want: unknown }[] };
  for (const row of fixture.rows) check(`modelState: ${row.name}`, JSON.stringify(modelState(row.meta, row.versions)) === JSON.stringify(row.want), modelState(row.meta, row.versions));
  check('listModels has the model', (await listModels()).map((x) => x.meta.id).join() === ID);

  console.log('\n== a version published from the bench (model.py bench and publish, #114)');
  const PROP = 'bench-cup';
  const propDir = path.join(library, 'models', PROP);
  run('new', PROP, '--name', 'Bench cup', '--type', 'prop', '--style', 'cute', '--asked', 'A chipped cup');
  const bench = run('bench', PROP, '--height', '0.12');
  check('model.py bench makes the bench', bench.code === 0 && bench.out.split('\n')[0] === path.join(propDir, 'bench'), bench);
  const benchV1 = path.join(propDir, 'bench', 'cast', `C01-${PROP}`, 'model', 'v1');
  put(path.join(benchV1, 'C01-model-v1.blend'), 'blend');
  put(path.join(benchV1, 'model.json'), { id: 'C01', name: 'Bench cup', kind: 'prop', version: 1, made: '2026-12-24', style: { id: 'cute', version: 2 },
    provenance: { kind: 'built', base: null }, checks: { proportions: 'n/a', weights: 'n/a', mouth: 'n/a' } });
  const published = run('publish', PROP, '--bench-version', '1');
  check('model.py publish copies bench v1 into v1', published.code === 0 && published.out === `published: ${PROP} v1 from bench C01 v1\n`, published);
  const bare = run('hand-in', PROP);
  check('model.py hand-in refuses it without a review sheet', bare.code === 1 && bare.err.startsWith('refused: v1 has no review sheet,'), bare);
  check('model.py hand-in --no-sheet takes it', run('hand-in', PROP, '--no-sheet', 'a cup, looked at in the bench').code === 0);
  const cup = await getModel(PROP);
  check('getModel: one version, v1, locked, its files (bench/ is none of them) and its record as the library\'s', !!cup && cup.status === 'in review'
    && JSON.stringify(cup.versions.map((v) => [v.v, v.locked])) === '[[1,true]]'
    && JSON.stringify(cup.versions[0].files) === JSON.stringify(['bench-cup-model-v1.blend', 'check/bench.json', 'model.json'])
    && cup.meta.rounds[0].no_sheet === 'a cup, looked at in the bench'
    && cup.versions[0].record?.id === PROP && cup.versions[0].record?.version === 1, cup && { ...cup, dir: undefined });
  check('listModels has both models, the bench none', (await listModels()).map((x) => x.meta.id).sort().join() === [PROP, ID].sort().join());
  for (const rel of ['bench/brief.md', `bench/cast/C01-${PROP}/model/v1/model.json`]) check(`modelFile ${rel}: undefined`, (await modelFile(PROP, rel)) === undefined);

  console.log('\n== AC 4: faces, voices, characters and locations unchanged');
  check('listLibrary: the same counts and items with models/ there', JSON.stringify(await listLibrary()) === before, await listLibrary());
  const save = await saveToLibrary({ kind: 'model', film: 'f', ref: 'x' });
  check('saveToLibrary refuses kind model', !save.ok && save.status === 400 && save.error === 'kind must be one of face, voice, character, location', save);
  console.log(`\nlibrary-model · ${checks} checks passed`);
}

main().catch((e) => { console.error(e); process.exitCode = 1; }).finally(() => rmSync(root, { recursive: true, force: true }));
