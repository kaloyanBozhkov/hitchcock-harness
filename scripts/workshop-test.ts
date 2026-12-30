// npx tsx scripts/workshop-test.ts
// The Workshop (src/server/workshop/, src/lib/workshop.ts, /api/workshop) on a temp library, with the studio's own
// model.py and a dry-run Alma: New model runs model.py new and bench, takes the attached pictures and asks the library's
// Alma for `modeler · <name>`; a prop, a missing recipe or no Blender is refused in plain words; a start from a file takes one
// model file and where it is from; a generated one shows its price first, and only a press on the page, for the price it
// showed, writes the go on the quote's card (the studio's own generate.py quotes, with no key and no network); v1's sheet
// shows once handed in; notes open round 2 and v2 stands beside v1; after three rounds the next needs the owner's yes; the
// buttons work only with a page's own headers, and every press of Approve is logged with where it came from before it is
// made, with one sum over the version's files; an older version can be approved, a version changed since its hand-in
// cannot; an approval the owner's last press is not behind (forged, reordered, dated ahead, its files and sums rewritten)
// is not ready until it is approved again; discard hides and deletes nothing, delete needs a discarded model that was never approved; the checks at a
// glance never pass over a failure; the file route's path checks. The temp folder is deleted after; never a real Alma.
import { AsyncLocalStorage } from 'node:async_hooks';
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { chmodSync, existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, realpathSync, rmSync, symlinkSync, utimesSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import type { Turn } from '../src/components/workshop/turn';

// Next's server sets this before any of its modules load; the routes below run in a stand-in request scope
(globalThis as { AsyncLocalStorage?: unknown }).AsyncLocalStorage = AsyncLocalStorage;

const root = realpathSync(mkdtempSync(path.join(os.tmpdir(), 'workshop-test-')));
const STUDIO = path.resolve('studio');
const library = path.join(root, 'assets', 'library');
const models = path.join(library, 'models');
const harness = path.join(root, 'harness');
mkdirSync(library, { recursive: true });
Object.assign(process.env, {
  HARNESS_FILM_REPO: STUDIO, HARNESS_DRIVE_ROOT: path.join(root, 'assets'), HARNESS_LIBRARY: library, HARNESS_DIR: harness,
  HARNESS_ALMA_DRYRUN: '1', HARNESS_ALMA_DRYRUN_FILE: path.join(root, 'told.jsonl'), HARNESS_NO_CUT_WATCH: '1', BLENDER_BIN: path.join(root, 'blender'), PYTHONDONTWRITEBYTECODE: '1',
});
delete process.env.MOCK;

let checks = 0;
function check(what: string, ok: boolean, got?: unknown): void {
  checks++;
  if (!ok) { console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got).slice(0, 900)}`}`); throw new Error(`failed: ${what}`); }
  console.log(`ok · ${what}`);
}
const put = (file: string, data: unknown = 'x'): string => { mkdirSync(path.dirname(file), { recursive: true }); writeFileSync(file, typeof data === 'string' ? data : JSON.stringify(data)); return file; };
const json = <T = Record<string, unknown>>(file: string): T => JSON.parse(readFileSync(file, 'utf8')) as T;
const lines = (file: string): Record<string, unknown>[] => (existsSync(file) ? readFileSync(file, 'utf8').trim().split('\n').filter(Boolean).map((l) => JSON.parse(l) as Record<string, unknown>) : []);
/** What Alma was told, "<thread>: <message>" each; `heard(n)` waits for the n-th (her queue drains on its own). */
const told = () => lines(process.env.HARNESS_ALMA_DRYRUN_FILE!).map((l) => `${l.film}: ${l.text}`);
async function heard(n: number): Promise<string> {
  for (let i = 0; i < 1500 && told().length < n; i++) await new Promise((done) => setTimeout(done, 20));   // 30 s: a busy machine
  return told().length === n ? told()[n - 1] : `heard ${told().length} messages, not ${n}`;
}
const sum = (file: string): string => `sha256:${createHash('sha256').update(readFileSync(file)).digest('hex')}`;

async function main(): Promise<void> {
  const { pythonBin } = await import('../src/server/config');
  const lib = await import('../src/lib/workshop');
  const { newModel, parseNewModel, sendNotes, askAgain, discard } = await import('../src/server/workshop/actions');
  const { workshopList, workshopView, blockedWhy, workshopShown } = await import('../src/server/workshop/view');
  const { approvalsLog, clicks, pressBehind } = await import('../src/server/workshop/click');
  const { Writer } = await import('../src/server/actions/writes');
  const { approveModel } = await import('../src/server/library/models');
  const { parseHarnessAction, actionLabel } = await import('../src/components/lib/harnessAction');
  const { turntableUrls } = await import('../src/components/workshop/common');
  const { Turntable, isTurned, makeTurn } = await import('../src/components/workshop/turn');
  const py = (...args: string[]) => { const r = spawnSync(pythonBin(), [path.join(STUDIO, 'tools', 'blender', 'model.py'), ...args], { cwd: STUDIO, encoding: 'utf8', env: process.env }); if (r.status !== 0) throw new Error(`model.py ${args.join(' ')}: ${r.stdout}${r.stderr}`); return r.stdout; };
  const recipe = put(path.join(root, 'model.md'), '# Model');
  const refused = async (what: string, p: () => unknown, status: number, said: string) => {
    const e = await Promise.resolve().then(p).then(() => undefined, (x: unknown) => x as Error & { status?: number });
    check(`${what}: refused (${status}), "${said}"`, e?.status === status && e.message.includes(said), e ? [e.status, e.message] : 'not refused');
  };

  // ---- the checks at a glance
  const g = (...r: string[]) => r.map((result, i) => ({ title: ['Import', 'Rig', 'Face', 'Figure check'][i], result: lib.gateResult(result) }));
  const VERDICTS: [string[], string, string][] = [
    [['pass', 'pass', 'pass', 'pass'], 'ok', 'All checks passed'],
    [['n/a', 'n/a', 'n/a', 'pass'], 'ok', 'All checks passed'],
    [['pass', 'fail', 'warn', 'not_run'], 'bad', 'Failed: Rig · A warning: Face · Not checked: Figure check'],
    [['pass', 'pass', 'warn', 'pass'], 'warn', 'A warning: Face'],
    [['n/a', 'n/a', 'not_run', 'pass'], 'unknown', 'Not checked: Face'],
    [['pass', 'splendid', 'pass', 'pass'], 'unknown', 'Not known: Rig'],
    [['n/a', 'n/a', 'n/a', 'n/a'], 'unknown', 'Nothing here needed a check'],
    [[], 'unknown', 'No checks were kept with this version'],
  ];
  for (const [r, tone, words] of VERDICTS) { const v = lib.verdict(g(...r)); check(`verdict · ${r.join(', ') || 'none'}: ${words}`, v.tone === tone && v.words === words, v); }
  const full = (...r: string[]) => g(...r).map((x) => ({ key: x.title, failed: [], measures: [], ...x }));
  check('against approving: nothing for a clean version, else what stands against it', lib.againstApproving({ gates: full('pass', 'pass', 'pass', 'pass'), sheet: true }) === undefined
    && lib.againstApproving({ gates: full('pass', 'fail'), sheet: false, noSheet: 'x' }) === 'Failed: Rig. It has no review sheet of its own.' && lib.againstApproving({ gates: full('pass'), sheet: false }) === 'It has no review sheet.');
  check('the rig and the mouth in words', lib.rigWords({ kind: 'auto_weights' }) === 'path B, a skin that bends' && lib.rigWords({ kind: 'auto_weights', map: 'meshy' }) === 'path D, a bought rig' && lib.rigWords({ kind: 'own' }) === 'its own rig and movements' && lib.rigWords(null) === 'no rig yet'
    && lib.faceWords({ mouth: 'texture', blink: 'texture' }) === 'drawn mouth, blinks' && lib.faceWords({ mouth: 'shape_keys', blink: null }) === 'its own mouth shapes, does not blink' && lib.faceWords(null) === 'no mouth yet');

  const st = (o: object) => lib.standing({ waits: false, rounds: 3, ...o });
  check('where it stands: the version films get is the approved one, not the newest', st({ newest: 3, approved: 1, newestApproved: true }).next === 'v1 is approved, and films get it. v3 is newer, and was approved before.'
    && st({ newest: 2, approved: 1 }).bar === 'v1 is approved; v2 is newer and not approved' && st({ newest: 3, approved: 3 }).bar === 'v3 is approved, and films get it');
  check('…a newer one that waits, a round open, one that is not ready', st({ newest: 2, approved: 1, waits: true }).bar === 'v2 waits for you; films get v1' && st({ newest: 2, waits: true }).bar === 'v2 waits for you'
    && st({ newest: 1, approved: 1, open: { v: 2, round: 2, mine: true } }).next === 'Round 2 is open, from your notes. It makes v2. Meanwhile v1 is approved, and films get it.' && st({ newest: 1, approved: 1, notReady: true }).bar === 'v1 is approved, but films cannot use it yet');

  check('what a press answered: a refusal goes once the model has moved on; that Alma did not get the message stays, though the same press opened the round',
    lib.onceMoved({ text: 'refused' }) === undefined && lib.onceMoved(undefined) === undefined && lib.onceMoved({ text: 'untold', keep: true })?.text === 'untold');

  // ---- when no model can be made
  check('no recipe for the Modeler: said', /is not in this version of the app yet/.test(blockedWhy(path.join(root, 'none.md')) ?? ''));
  const hidden = process.env.PATH;
  process.env.PATH = '/nowhere';
  check('no Blender: said, and with no model either the menu has no Workshop', existsSync('/Applications/Blender.app') || (/Blender was not found/.test(blockedWhy(recipe) ?? '') && !(await workshopShown())), blockedWhy(recipe));
  process.env.PATH = hidden;
  put(path.join(root, 'blender'), '#!/bin/sh\n');
  chmodSync(path.join(root, 'blender'), 0o755);
  check('with both: nothing in the way, and the menu has it', blockedWhy(recipe) === undefined && (await workshopShown()));
  const empty = await workshopList();
  check('an empty library: no models, the shipped styles by name', empty.models.length === 0 && empty.styles.some((s) => s.id === 'blocky' && s.name === 'Blocky') && empty.styles.some((s) => s.id === 'cute'), empty);

  // ---- the heights a style's characters pass at, from the studio's own file
  const { modelStyles } = await import('../src/server/workshop/view');
  const own = put(path.join(library, 'styles', 'paper', 'style.json'), { id: 'paper', version: 1, name: 'Paper' });
  const tall = async (file: unknown) => Object.fromEntries((await modelStyles(typeof file === 'string' ? file : put(path.join(root, 'heights.json'), file))).map((s) => [s.id, s.heights]));
  const known = await tall({ boxes: { default: 0.8, least: 0.5, most: 1.1 }, rounded: { default: 2, least: 1.5, most: 2.25 } });
  check('heights: boxes for a style of stiff parts, rounded for any other, one of the owner\'s own among them', JSON.stringify([known.blocky, known.cute, known.paper]) === JSON.stringify([{ start: 0.8, least: 0.5, most: 1.1 }, { start: 2, least: 1.5, most: 2.25 }, { start: 2, least: 1.5, most: 2.25 }]), known);
  check('…missing, broken or senseless: every style is there, with no heights', (await Promise.all([path.join(root, 'none.json'), put(path.join(root, 'bad.json'), '{'), { boxes: { default: 9, least: 1, most: 2 }, rounded: { default: '1' } }].map(tall))).every((s) => 'blocky' in s && Object.values(s).every((h) => h === undefined)));
  const two = put(path.join(root, 'heights.json'), { boxes: { default: 0.8, least: 0.5, most: 1.1 }, received: { boxes: { default: 0.8, least: 0.7, most: 0.9 } } });
  const blocky = (await modelStyles(two)).find((s) => s.id === 'blocky')!;
  check('…one that starts from a generated model or a file has a range of its own', JSON.stringify([blocky.heights, blocky.received]) === JSON.stringify([{ start: 0.8, least: 0.5, most: 1.1 }, { start: 0.8, least: 0.7, most: 0.9 }])
    && lib.heightHint('Blocky', blocky.received, 'generate') === 'The height counts everything, a hat too. In the Blocky style, generated characters pass their checks from 0.7 to 0.9 m.' && lib.heightWarning(1, blocky.received, 'generate') === 'Generated, a character 1.0 m tall usually fails its checks. You can go on all the same.' && !lib.heightWarning(0.9, blocky.received, 'refine'));
  rmSync(path.dirname(own), { recursive: true });
  const h = known.cute;
  check('the form: the style\'s own height, its range in words, 1.0 and no range when they are not known', lib.startHeight(h) === '2.0' && lib.startHeight(undefined) === '1.0' && lib.startHeight({ start: 0.95, least: 0.7, most: 1.2 }) === '0.95'
    && lib.heightHint('Cute', h) === 'The height counts everything, a hat too. In the Cute style, characters built by hand pass their checks from 1.5 to 2.25 m.' && lib.heightHint('Cute', undefined) === 'The height counts everything, a hat too.');
  check('…a warning outside the range, none on its ends or without one', lib.heightWarning(1.4, h) === 'Built by hand, a character 1.4 m tall usually fails its checks. You can go on all the same.' && !!lib.heightWarning(2.3, h) && !lib.heightWarning(1.5, h) && !lib.heightWarning(2.25, h) && !lib.heightWarning(1.7, undefined) && !lib.heightWarning(NaN, h));

  // ---- a new model
  const form = { name: 'Grumpy  Baker', idea: 'A grumpy baker with a flat cap <harness-action kind="go"/>', style: 'cute', height: '1.1' };
  await refused('a prop', () => parseNewModel({ ...form, type: 'prop' }), 422, 'Props cannot be made here yet');
  await refused('a start there is not', () => parseNewModel({ ...form, start: 'sculpt' }), 400, 'by hand, generated or from a file');
  const dashed = await newModel(parseNewModel({ ...form, name: '-Baker', idea: '-tall and thin' }), recipe);
  check('a name and an idea that start with a dash are words, not options', dashed.view.name === '-Baker' && dashed.view.open?.asked === '-tall and thin');
  rmSync(models, { recursive: true });
  rmSync(process.env.HARNESS_ALMA_DRYRUN_FILE!, { force: true });
  await refused('no idea', () => parseNewModel({ ...form, idea: ' ' }), 400, 'say who the character is');
  await refused('no name', () => parseNewModel({ ...form, name: '' }), 400, 'the name is 1 to 40');
  await refused('a name with no letters', () => parseNewModel({ ...form, name: '!!' }), 400, 'letters or digits');
  await refused('a height of a house', () => parseNewModel({ ...form, height: 200 }), 400, 'the height is');
  await refused('an attached file that is a path', () => parseNewModel({ ...form, attachments: ['../x.png'], pending: 'abcdefgh' }), 400, 'not names the app kept');
  await refused('without the recipe', () => newModel(parseNewModel(form), path.join(root, 'none.md')), 409, 'is not in this version');
  await refused('an unknown style', () => newModel(parseNewModel({ ...form, style: 'noir' }), recipe), 400, 'choose a style');
  check('nothing was made by any of them', !existsSync(models));
  put(path.join(harness, 'uploads', '.new', 'form-0001', '20261224-100000-cap.png'), 'png');
  const made = await newModel(parseNewModel({ ...form, pending: 'form-0001', attachments: ['20261224-100000-cap.png'] }), recipe);
  const id = 'grumpy-baker';
  const dir = path.join(models, id);
  const meta = () => json<{ rounds: Record<string, unknown>[]; approvals: { v: number; at: string }[]; tags: string[]; name: string }>(path.join(dir, 'meta.json'));
  check('New model: model.py new made round 1, the owner\'s, by hand', made.view.id === id && meta().name === 'Grumpy Baker' && meta().rounds.length === 1 && meta().rounds[0].by === 'owner' && meta().rounds[0].start === 'build', meta());
  check('…model.py bench made its working film at the height, in the style', json<{ cast: Record<string, { height: number }> }>(path.join(dir, 'bench', 'previz', 'film.json')).cast.GRUMPY_BAKER.height === 1.1 && json<{ id: string }>(path.join(dir, 'bench', 'blender', 'style.json')).id === 'cute');
  check('…the attached picture is in source/, and shown', readdirSync(path.join(dir, 'source')).join() === 'cap.png' && made.view.source.join() === 'cap.png');
  const first = await heard(1);
  check('…the library\'s Alma is asked for the Modeler, with the recipe, the folder, the picture and the idea', first.startsWith('library: ') && first.includes('`modeler · Grumpy Baker · grumpy-baker`') && first.includes(recipe) && first.includes(dir) && first.includes(path.join(dir, 'source', 'cap.png')) && first.includes('flat cap'), first);
  check('…a tag typed into the idea is defused; the one real tag is the app\'s', (first.match(/<harness-action/g) ?? []).length === 1 && first.includes('‹harness-action'));
  check('…round 1 is open: nothing to look at yet', made.view.status === 'draft' && made.view.versions.length === 0 && made.view.open?.v === 1 && !made.view.preset && !made.untold);
  const twin = await newModel(parseNewModel(form), recipe);
  check('the same name again: a folder of its own', twin.view.id === 'grumpy-baker-2' && (await heard(2)).includes('grumpy-baker-2'));
  await refused('notes while the round is open', () => sendNotes(id, 'rounder', 0, false, recipe), 409, 'round 1 is open');
  const again = await askAgain(id, recipe);
  check('Ask again: the same ask, for the same round', !again.untold && /model-again[^]*modeler · Grumpy Baker/.test(await heard(3)) && meta().rounds.length === 1);

  // ---- versions handed in, with their sheets
  const gate = (key: string, title: string, result: string, more: object = {}) => ({ key, title, result, from: `check/${key}.json`, failed: [], measures: [], ...more });
  /** The turntable's size: v1 is from when it was 480, before 30 December 2026. */
  const sideOf = (v: number): number => (v === 1 ? 480 : 1080);
  /** v<v>/ written as publish and review_sheet.py leave it, then handed in. */
  const handIn = (v: number, o: { gates?: ReturnType<typeof gate>[]; words?: Record<string, string>; items?: object[]; schema?: number; noSheet?: string; notes?: string } = {}) => {
    const at = path.join(dir, `v${v}`);
    py('next', id);
    put(path.join(at, `${id}-model-v${v}.blend`), `blend ${v}`);
    put(path.join(at, 'model.json'), { id, name: 'Grumpy Baker', version: v, made: '2026-12-24', height: 1.1, style: { id: 'cute', version: 2 }, provenance: { kind: 'built', by: 'modeler', base: null } });
    if (o.notes) put(path.join(at, `notes-v${v}.md`), o.notes);
    if (o.noSheet) { py('hand-in', id, '--no-sheet', o.noSheet); return; }
    for (const f of ['turntable.mp4', 'front.png', 'back.png']) put(path.join(at, 'review', f), `${f} ${v}`);
    const gates = o.gates ?? [gate('import', 'Import', 'pass'), gate('rig', 'Rig', 'pass'), gate('face', 'Face', 'pass'), gate('scene', 'Figure check', 'pass')];
    put(path.join(at, 'review', 'stats.json'), { schema: 1, height: 1.1, polys: { triangles: 28000, budget: 30000 }, materials: [{}, {}], provenance: { kind: 'built' }, cost: { eur: 0, cap_eur: 10 }, gates });
    put(path.join(at, 'review', 'index.json'), {
      schema: o.schema ?? 1, id, version: v, gates: o.words ?? Object.fromEntries(gates.map((x) => [x.key, x.result])),
      made_from: { [`${id}-model-v${v}.blend`]: sum(path.join(at, `${id}-model-v${v}.blend`)), 'model.json': sum(path.join(at, 'model.json')) },
      items: o.items ?? [
        { key: 'turntable', title: 'Turntable', files: [{ file: 'turntable.mp4', kind: 'video', label: 'turntable', w: sideOf(v), h: sideOf(v), poster: 'front.png' }] },
        { key: 'stills', title: 'Four sides', files: [{ file: 'front.png', kind: 'image', label: 'front' }, { file: 'back.png', kind: 'image', label: 'back' }, { file: 'side.png', kind: 'image', label: 'side' }] },
        { key: 'rig', title: 'Rig', files: [], missing: 'not rigged yet' },
        { key: 'talk', title: 'Talking test', files: [{ file: '../../meta.json', kind: 'image', label: 'x' }] },
      ],
    });
    py('hand-in', id);
  };
  handIn(1, { notes: '**Asked** a flat cap.', gates: [gate('import', 'Import', 'pass'), gate('rig', 'Rig', 'fail', { failed: ['joint_collapse'], measures: [{ name: 'joint_collapse', value: 0.4, limit: '>= 0.6', state: 'fail', note: 'worst at the left elbow' }] }), gate('face', 'Face', 'warn', { failed: ['lids_closed'] }), gate('scene', 'Figure check', 'not_run')] });
  let v = (await workshopView(id))!;
  check('v1 handed in: it waits for the owner, with what was asked and the Modeler\'s notes', v.status === 'in review' && v.versions.length === 1 && v.versions[0].asked.startsWith('A grumpy baker') && v.versions[0].notes === '**Asked** a flat cap.' && !v.open);
  const [v1] = v.versions;
  check('…its checks as they are: a failure, a warning and one not run, with the numbers', lib.verdict(v1.gates).tone === 'bad' && v1.gates?.[1].measures[0].note === 'worst at the left elbow' && v1.gates[2].result === 'warn' && !v1.gatesFromRecord, v1.gates);
  check('…its sheet item by item: a file not in the folder is named, a missing item says why, a path is no file name',
    JSON.stringify(v1.items?.map((i) => [i.key, i.files.length, i.missing])) === JSON.stringify([['turntable', 1, null], ['stills', 2, 'not in the folder: side.png'], ['rig', 0, 'not rigged yet'], ['talk', 0, 'nothing here, and the sheet does not say why']]), v1.items);
  const row = (await workshopList()).models.find((m) => m.id === id)!;
  check('…and on the list: its front picture and its checks', row.v === 1 && row.picture === 'v1/review/front.png' && lib.verdict(row.gates).tone === 'bad' && row.status === 'in review', row);

  // ---- notes, rounds and the cap
  await refused('empty notes', () => sendNotes(id, '  ', 1, false, recipe), 409, 'notes are 1 to');
  const r2 = await sendNotes(id, 'a rounder belly', 1, false, recipe);
  check('Notes: round 2 opens beside v1, the owner\'s words kept', r2.view.status === 'draft' && r2.view.open?.v === 2 && r2.view.open.asked === 'a rounder belly' && r2.view.versions.length === 1 && meta().rounds[1].by === 'owner');
  check('…and the Modeler is asked for again, with the notes', /model-notes[^]*round 2[^]*a rounder belly/.test(await heard(4)));
  handIn(2, { words: { import: 'pass', rig: 'pass', face: 'pass', scene: 'fail' } });
  v = (await workshopView(id))!;
  check('v2 stands beside v1, the newest first', v.versions.map((x) => x.v).join() === '2,1' && v.versions[0].asked === 'a rounder belly' && !v.capped);
  check('…a sheet from before the pictures were larger, beside one of now: each as it was made', v.versions.map((x) => x.items?.find((i) => i.key === 'turntable')?.files[0].w).join() === '1080,480', v.versions.map((x) => x.items?.[0]));
  const turning = turntableUrls(id, v.versions[0])!;
  const drawn = renderToStaticMarkup(createElement(Turntable, { ...turning, label: 'v2', t: {} as Turn }));
  check('…the still before the turntable is a small one, and not the whole picture', /front\.png&(?:amp;)?of=[0-9a-f]+&(?:amp;)?w=960"/.test(decodeURIComponent(drawn)) && !turning.src.includes('w='), drawn);
  check('…and nothing but how long the video is gets loaded before it is on the screen', drawn.includes('preload="metadata"'), drawn);
  const t = makeTurn();
  const wished: boolean[] = [];
  const wish = (f: () => void) => { const off = t.subscribe(() => wished.push(isTurned(t))); f(); off(); return wished.splice(0).join(); };
  // React's development mode takes a page down once right after it is up: the turn says then that it stands still
  check('…a turn that only stops was not turned by anybody, and one that is turned or plays was', wish(t.stop) === 'false' && wish(() => t.turn(0.3)) === 'true' && wish(() => t.turn(0)) === 'false' && wish(t.start) === 'true');
  t.stop();
  check('…a sheet whose two files differ shows the worse word', v.versions[0].gates?.find((x) => x.key === 'scene')?.result === 'fail');
  await sendNotes(id, 'a smaller hat', 2, false, recipe);
  await refused('notes on v1 while v2 is the newest', () => sendNotes(id, 'x', 1, false, recipe), 409, 'round 3 is open');
  handIn(3, { noSheet: 'the Mac was away' });
  v = (await workshopView(id))!;
  check('v3 without a sheet: the reason in its place, its checks from the record, none of them passed', v.versions[0].noSheet === 'the Mac was away' && !v.versions[0].items && !!v.versions[0].gatesFromRecord && lib.verdict(v.versions[0].gates).words === 'Not checked: Import, Rig, Face · Not known: Figure check', v.versions[0]);
  check('three rounds: the next needs the owner\'s yes', v.capped && v.waits);
  await refused('notes written on v2, sent after v3 was handed in', () => sendNotes(id, 'x', 2, true, recipe), 409, 'these notes are on v2, and v3 was handed in meanwhile');
  await refused('notes that name no version', () => sendNotes(id, 'x', undefined, true, recipe), 409, 'Not sent');
  const messages = 5;
  await heard(messages);
  await refused('notes for round 4 without the owner\'s yes', () => sendNotes(id, 'again', 3, false, recipe), 409, 'needs your yes');
  check('…nothing was written or sent', meta().rounds.length === 3 && told().length === messages);

  // ---- the routes: the owner's own click
  const { workAsyncStorage } = await import('next/dist/server/app-render/work-async-storage.external');
  const act = await import('../src/app/api/workshop/[id]/[act]/route');
  const list = await import('../src/app/api/workshop/route');
  const file = await import('../src/app/api/workshop/[id]/file/route');
  const scoped = <T>(fn: () => T): T => workAsyncStorage.run({ route: '/api/workshop', forceStatic: true } as never, fn) as T;
  const PAGE = { host: 'localhost:8800', origin: 'http://localhost:8800', referer: `http://localhost:8800/workshop/${id}`, 'sec-fetch-site': 'same-origin', 'sec-fetch-mode': 'cors', 'user-agent': 'Safari', cookie: 'hh_auth=secret' };
  /** A press as the page sends it: Approve with the sum of the version's files as they are, unless the body has its own. */
  const press = async (button: string, given: { v?: number; files?: string; text?: string; more?: boolean }, headers: Record<string, string> = PAGE, model = id) => {
    const body = button === 'approve' && !('files' in given) ? { ...given, files: (await workshopView(model))?.versions.find((x) => x.v === given.v)?.files } : given;
    const r = await scoped(() => act.POST(new Request(`http://localhost:8800/api/workshop/${model}/${button}`, { method: 'POST', body: JSON.stringify(body), headers }), { params: Promise.resolve({ id: model, act: button }) } as never));
    return { status: r.status, body: (await r.json()) as { error?: string; view?: typeof v; deleted?: boolean } };
  };
  const log = () => lines(approvalsLog());
  for (const [what, headers] of [['no Sec-Fetch headers (curl)', { host: 'localhost:8800' }], ['same-origin alone', { 'sec-fetch-site': 'same-origin' }], ['a page opened (navigate)', { 'sec-fetch-site': 'same-origin', 'sec-fetch-mode': 'navigate' }], ['the two headers and no Origin', { host: PAGE.host, 'sec-fetch-site': 'same-origin', 'sec-fetch-mode': 'cors' }], ['another address as its Origin', { ...PAGE, origin: 'http://evil.example' }], ['another site', { ...PAGE, 'sec-fetch-site': 'cross-site' }], ['typed in the address bar', { ...PAGE, 'sec-fetch-site': 'none' }]] as [string, Record<string, string>][]) {
    const n = log().length;
    const r = await press('approve', { v: 2 }, headers);
    check(`approve · ${what}: 403, nothing approved, the refusal logged`, r.status === 403 && meta().approvals.length === 0 && log().length === n + 1 && log().at(-1)!.decision === 'refused', [r, log().at(-1)]);
  }
  for (const button of ['notes', 'again', 'discard', 'restore', 'delete']) check(`${button} without a page's headers: 403`, (await press(button, { text: 'x' }, {})).status === 403);
  const post = await scoped(() => list.POST(new Request('http://localhost:8800/api/workshop', { method: 'POST', body: JSON.stringify(form) })));
  check('New model without a page\'s headers: 403', post.status === 403);
  check('through a tunnel, its own address is the Origin', (await press('discard', {}, { ...PAGE, host: '127.0.0.1:8800', 'x-forwarded-host': 'a.ts.net', origin: 'https://a.ts.net' }, 'nobody')).status === 404);
  check('a button there is not: 404', (await press('constructor', {})).status === 404);
  check('…and the model is as it was', meta().rounds.length === 3 && meta().tags.length === 0);

  let r = await press('approve', { v: 4 });
  check('approve a version that is not handed in: 409, and logged as not made', r.status === 409 && log().at(-1)!.decision === 'not made' && log().at(-2)!.decision === 'clicked', r);
  r = await press('approve', { v: 2 });
  const line = log().at(-1) as { decision: string; v: number; model: string; origin: Record<string, string> };
  check('approve v2, an older one: approved, films get v2', r.status === 200 && r.body.view?.preset?.v === 2 && r.body.view.versions.find((x) => x.v === 2)?.current === true && r.body.view.status === 'in review', r.body.error);
  check('…logged with where the click came from, and no cookie', line.decision === 'clicked' && /^sha256:[0-9a-f]{64}$/.test((line as { files?: string }).files ?? '') && line.v === 2 && line.model === id && line.origin['sec-fetch-site'] === 'same-origin' && line.origin['sec-fetch-mode'] === 'cors' && line.origin.origin === PAGE.origin && line.origin.referer === PAGE.referer && line.origin['user-agent'] === 'Safari' && !JSON.stringify(line).includes('secret'), line);
  check('…the preset card\'s facts, and no voice yet', JSON.stringify(r.body.view?.preset) === JSON.stringify({ v: 2, style: { id: 'cute', version: 2 }, height: 1.1, rig: null, face: null, voice: null, castable: true, ready: true }), r.body.view?.preset);
  check('…a press stands behind it, and the owner has decided: nothing waits', !r.body.view?.versions.some((x) => x.noClick) && !r.body.view?.waits && !(await workshopList()).models.find((m) => m.id === id)!.waits);
  check('…nothing was sent to Alma', told().length === messages);
  check('approve it again: 409', (await press('approve', { v: 2 })).status === 409);
  put(path.join(dir, 'v1', 'review', 'front.png'), 'another picture');
  r = await press('approve', { v: 1 });
  check('a version changed since its hand-in is not approved', r.status === 409 && /changed since it was handed in: review\/front.png/.test(r.body.error ?? '') && meta().approvals.length === 1, r);
  rmSync(approvalsLog());
  mkdirSync(approvalsLog());
  r = await press('approve', { v: 3 });
  check('an approval that cannot be logged is not made', r.status === 500 && /could not be written into the approvals log/.test(r.body.error ?? '') && meta().approvals.length === 1, r);
  rmSync(approvalsLog(), { recursive: true });
  // ---- ready for a film: the server's word (#39 asks castReady)
  const { castReady } = await import('../src/server/workshop/ready');
  v = (await workshopView(id))!;
  check('with its log line gone, the approval of v2 has no click behind it: not ready, on the page, the list and for casting', v.preset?.ready === false && !!v.preset.noClick && v.versions.find((x) => x.v === 2)?.noClick === true
    && /no click of yours/.test((await workshopList()).models.find((m) => m.id === id)!.notReady ?? '') && (await castReady(id))?.ready === false);
  const before = readFileSync(path.join(dir, 'meta.json'), 'utf8');
  r = await press('approve', { v: 2 });
  check('approving v2 once more is the click that was missing: ready, meta.json untouched', r.status === 200 && r.body.view?.preset?.ready === true && readFileSync(path.join(dir, 'meta.json'), 'utf8') === before && (await castReady(id))?.ready === true, r);
  check('…and once is enough: 409 after it', (await press('approve', { v: 2 })).status === 409);
  const record = readFileSync(path.join(dir, 'v2', 'model.json'), 'utf8');
  put(path.join(dir, 'v2', 'model.json'), record.replace('1.1', '9.9'));
  v = (await workshopView(id))!;
  check('a version changed after its approval: not ready, with what changed', v.preset?.ready === false && /v2 is not what was approved: changed since it was handed in: model.json/.test(v.preset.why ?? '') && /model.json/.test(v.versions.find((x) => x.v === 2)?.changed ?? ''), v.preset);
  put(path.join(dir, 'v2', 'model.json'), record);
  put(path.join(dir, 'v2', '.hidden'), 'x');
  check('…a hidden file added too', /\.hidden/.test((await castReady(id))?.why ?? ''));
  rmSync(path.join(dir, 'v2', '.hidden'));
  put(path.join(dir, 'v2', '.DS_Store'), 'x');
  check('…the Mac\'s own files are nothing; put back as it was, it is ready', (await castReady(id))?.ready === true);

  // the press carries the files the page showed
  const shown = (await workshopView(id))!.versions.find((x) => x.v === 3)!.files!;
  for (const [what, files] of [['the files of another version', (await workshopView(id))!.versions.find((x) => x.v === 2)!.files], ['no files at all', undefined]] as const) {
    r = await press('approve', { v: 3, files });
    check(`a press with ${what}: refused, nothing approved, and it counts for nothing`, r.status === 409 && r.body.error === 'Not approved: v3 changed since this page loaded it: look again' && meta().approvals.length === 1 && (await castReady(id))?.ready === true, r);
  }
  const as = readFileSync(path.join(dir, 'meta.json'), 'utf8');
  const other = JSON.parse(as) as { rounds: { sums: Record<string, string> }[] };
  put(path.join(dir, 'v3', 'model.json'), readFileSync(path.join(dir, 'v3', 'model.json'), 'utf8') + '\n');
  other.rounds[2].sums['model.json'] = sum(path.join(dir, 'v3', 'model.json'));
  put(path.join(dir, 'meta.json'), other);
  r = await press('approve', { v: 3, files: shown });
  check('a version changed under an open page, its sums with it: the press on what was shown is refused', r.status === 409 && /look again/.test(r.body.error ?? ''), r);
  put(path.join(dir, 'v3', 'model.json'), readFileSync(path.join(dir, 'v3', 'model.json'), 'utf8').replace(/\n$/, ''));
  put(path.join(dir, 'meta.json'), as);

  // the approval rewritten in meta.json, the log untouched: each is seen, and a press mends it
  const metaFile = path.join(dir, 'meta.json');
  const good = readFileSync(metaFile, 'utf8');
  type Meta = { rounds: { v?: number; sums?: Record<string, string> }[]; approvals: { v: number; at: string; by: string }[] };
  const forge = async (what: string, change: (m: Meta) => void, said: string) => {
    const m = JSON.parse(good) as Meta;
    change(m);
    put(metaFile, m);
    const c = await castReady(id);
    check(`rewritten in meta.json · ${what}: not ready, "${said}"`, c?.ready === false && !!c.noClick && c.why!.includes(said), c);
  };
  put(path.join(dir, 'v2', 'model.json'), record.replace('1.1', '9.9'));
  await forge('v2\'s files changed and its sums with them', (m) => { m.rounds[1].sums!['model.json'] = sum(path.join(dir, 'v2', 'model.json')); }, 'v2 has other files now than when you approved it');
  r = await press('approve', { v: 2 });
  check('…approving it as it is now is a yes to those files', r.body.view?.preset?.ready === true, r);
  put(path.join(dir, 'v2', 'model.json'), record);
  put(metaFile, good);
  check('…and to no others: with the first files back it is not ready again', (await castReady(id))?.ready === false);
  await press('approve', { v: 2 });
  put(path.join(dir, 'v1', 'review', 'front.png'), 'front.png 1');   // v1 as it was handed in
  await press('approve', { v: 1 });
  await press('approve', { v: 2 });
  check('v1, then v2 approved: v2 is ready', (await castReady(id))?.v === 2 && (await castReady(id))?.ready === true);
  const both = readFileSync(metaFile, 'utf8');
  const back = async (what: string, change: (a: Meta['approvals']) => Meta['approvals']) => {
    const m = JSON.parse(both) as Meta;
    put(metaFile, { ...m, approvals: change(m.approvals) });
    const c = await castReady(id);
    check(`rewritten in meta.json · ${what}: v1 is not ready, though it was approved once`, c?.v === 1 && c.ready === false && !!c.noClick && /was not v1/.test(c.why ?? ''), c);
  };
  await back('v2\'s last approval removed', (a) => a.slice(0, -1));
  await back('v1\'s old approval copied after it', (a) => [...a, a[a.length - 2]]);
  await back('the two swapped', (a) => [...a.slice(0, -2), a[a.length - 1], a[a.length - 2]]);
  put(metaFile, both);
  await forge('an approval dated in the future', (m) => { m.approvals.push({ v: 1, at: '2099-01-01T00:00:00Z', by: 'owner' }); }, 'was not v1');
  r = await press('approve', { v: 1 });
  check('…pressing Approve mends that one too', r.status === 200 && r.body.view?.preset?.v === 1 && r.body.view.preset.ready === true, r);
  put(metaFile, both);
  await press('approve', { v: 2 });
  check('back to v2, by a press', (await castReady(id))?.ready === true);
  const c = (n: number, files?: string) => ({ at: '2026-12-24T10:00:00Z', model: 'a', v: n, decision: 'clicked' as const, origin: {}, ...(files ? { files } : {}) });
  check('which press stands behind a version: the model\'s last one, for it and its files', pressBehind('a', 1, 'x', [c(2, 'y'), c(1, 'x')]) === 'yes' && pressBehind('a', 1, 'x', []) === 'never' && pressBehind('b', 1, 'x', [c(1, 'x')]) === 'never'
    && pressBehind('a', 1, 'x', [c(1, 'x'), c(2, 'y')]) === 'other version' && pressBehind('a', 1, 'z', [c(1, 'x')]) === 'other files');
  check('…a line from before the files were in it stands behind nothing, nor does a version without its sums', pressBehind('a', 1, 'x', [c(1)]) === 'other files' && pressBehind('a', 1, undefined, [c(1)]) === 'other files');
  const n0 = (await clicks()).length;
  await press('approve', { v: 9 });
  check('…a press that made nothing does not count', (await clicks()).length === n0 && (await castReady(id))?.ready === true);

  // ---- a yes to Alma's question; a sheet from a newer tool
  r = await press('notes', { text: 'one more, with a moustache', v: 3, more: true });
  check('one more round, on the owner\'s yes (here the app has no recipe for the Modeler: said, nothing written)', existsSync(path.resolve('recipes', 'model.md')) ? r.status === 200 : r.status === 409 && meta().rounds.length === 3, r.body.error);
  if (meta().rounds.length === 3) await sendNotes(id, 'one more, with a moustache', 3, true, recipe);
  handIn(4, { schema: 2 });
  v = (await workshopView(id))!;
  check('a sheet newer than this page reads: said, its checks from the record', v.versions[0].v === 4 && /newer version of the tools/.test(v.versions[0].sheetProblem ?? '') && !v.versions[0].items && !!v.versions[0].gatesFromRecord);

  // ---- with the Modeler's own recipe in the app (#36): the buttons switch on by themselves, and its job name is ours
  const real = path.resolve('recipes', 'model.md');
  if (existsSync(real)) {
    check('the recipe is here: nothing in the way of a new model', blockedWhy() === undefined && (await workshopList()).blocked === undefined);
    const text = readFileSync(real, 'utf8');
    check('…it names the job as the app looks for it', text.includes('`modeler · <name> · <id>`') && (await workshopView(id))!.modelers[0] === `modeler · Grumpy Baker · ${id}`);
    const styles = (await workshopList()).styles;
    check('…the studio\'s heights are read for both shipped styles', ['blocky', 'cute'].every((s) => styles.find((x) => x.id === s)?.heights), styles);
    const pressed = await scoped(() => list.POST(new Request('http://localhost:8800/api/workshop', { method: 'POST', body: JSON.stringify({ ...form, name: 'Switched on' }), headers: PAGE })));
    check('…New model works from its button', pressed.status === 201 && existsSync(path.join(models, 'switched-on', 'bench')), pressed.status);
    check('…and going on with the round', (await press('again', {}, PAGE, 'switched-on')).status === 200);
    for (let i = 0; i < 1500 && !(told().at(-1) ?? '').includes('model-again'); i++) await new Promise((done) => setTimeout(done, 20));
    check('…Alma is sent to that recipe, for that job', told().slice(-2).every((t) => t.includes(real) && t.includes('`modeler · Switched on · switched-on`')), told().slice(-2));
    rmSync(path.join(models, 'switched-on'), { recursive: true });
    const n0 = told().length;
    const high = await newModel(parseNewModel({ ...form, name: 'Too tall', height: 1.7 }));
    check('…a height outside the range is made as asked, and Alma is told the user chose it', high.view.id === 'too-tall' && /1\.7 m tall[^]*the user chose it all the same/.test(await heard(n0 + 1)) && !told()[0].includes('chose it all the same'));
    rmSync(path.join(models, 'too-tall'), { recursive: true });
  }

  // ---- discard, bring back, delete
  r = await press('delete', {});
  check('delete a model that is not discarded: 409', r.status === 409 && existsSync(dir), r);
  r = await press('discard', {});
  check('Discard: hidden from the list, nothing deleted', r.status === 200 && !!r.body.view?.discarded && existsSync(path.join(dir, 'v1')) && meta().tags.join() === 'discarded');
  let l = await workshopList();
  check('…it is under the discarded ones', !l.models.some((m) => m.id === id) && l.discarded.some((m) => m.id === id));
  const said = spawnSync(pythonBin(), [path.join(STUDIO, 'tools', 'blender', 'model.py'), 'check', id], { cwd: STUDIO, encoding: 'utf8', env: process.env }).stdout;
  check('…model.py finds nothing wrong with it', /^ok: grumpy-baker /m.test(said), said);
  await refused('…notes on it', () => sendNotes(id, 'x', 4, true, recipe), 409, 'bring it back first');
  check('…approving it is refused until it is back', (await press('approve', { v: 3 })).status === 409);
  r = await press('delete', {});
  check('…its files stay: an approved version may be in a film', r.status === 409 && /a film may use/.test(r.body.error ?? '') && r.body.view === undefined && existsSync(path.join(dir, 'v2')), r);
  await press('restore', {});
  check('Bring it back: on the list again', (await workshopList()).models.some((m) => m.id === id) && meta().tags.length === 0);
  const n = existsSync(real) ? 9 : 6;
  await heard(n);
  await discard(twin.view.id, true);
  check('Discard while a round is open: Alma is told to stop its Modeler, and to delete nothing', /model-discarded[^]*delete nothing/.test(await heard(n + 1)));
  symlinkSync(path.join(models, twin.view.id), path.join(models, 'linked'));
  r = await press('delete', {}, PAGE, twin.view.id);
  check('Delete a discarded, never approved model: its folder is gone, and nothing else', r.status === 200 && r.body.deleted === true && !existsSync(path.join(models, twin.view.id)) && existsSync(dir) && !readdirSync(models).some((x) => x.startsWith('.deleted')), readdirSync(models));
  l = await workshopList();
  check('…and off both lists', ![...l.models, ...l.discarded].some((m) => m.id === twin.view.id));
  check('no such model: 404', (await press('discard', {}, PAGE, 'nobody')).status === 404);

  // ---- an approval made around the button
  await approveModel(id, 3, new Writer('test', (x) => x));
  v = (await workshopView(id))!;
  check('an approval that no press made: v3 is not ready, and it alone is marked', v.preset?.v === 3 && v.preset.ready === false && v.versions.filter((x) => x.noClick).map((x) => x.v).join() === '3');

  // ---- the Modeler's job, and a broken model
  put(path.join(models, 'grumpy-baker-9', 'meta.json'), { ...meta(), id: 'grumpy-baker-9' });
  check('the Modeler\'s job is told by the id, and by the name alone only while one model has it', v.modelers.join('|') === 'modeler · Grumpy Baker · grumpy-baker|modeler · Grumpy Baker' && (await workshopView(id))!.modelers.join('|') === 'modeler · Grumpy Baker · grumpy-baker');
  const { at: _at, ...noTime } = meta().rounds[0];
  void _at;
  put(path.join(models, 'grumpy-baker-9', 'meta.json'), { ...meta(), id: 'grumpy-baker-9', rounds: [noTime] });
  put(path.join(models, 'broken', 'meta.json'), '{');
  l = await workshopList();
  check('models that cannot be read are named, and the others are as they were', l.unreadable.join() === 'broken,grumpy-baker-9' && l.models.some((m) => m.id === id), l.unreadable);

  // ---- the file route
  const get = async (f: string) => (await scoped(() => file.GET(new Request(`http://localhost:8800/api/workshop/${id}/file?f=${encodeURIComponent(f)}`), { params: Promise.resolve({ id }) } as never))).status;
  check('the file route: a version\'s clip and a source picture', (await get('v2/review/turntable.mp4')) === 200 && (await get('source/cap.png')) === 200);
  put(path.join(root, 'outside.png'), 'secret');
  symlinkSync(path.join(root, 'outside.png'), path.join(dir, 'source', 'out.png'));
  put(path.join(dir, 'bench', 'x.png'), 'bench');
  check('…never "..", the bench, a link out, meta.json or a .blend', (await get('v2/../../x.png')) === 404 && (await get('bench/x.png')) === 404 && (await get('source/out.png')) === 404 && (await get('meta.json')) === 415 && (await get(`v2/${id}-model-v2.blend`)) === 415 && (await get('/etc/x.png')) === 404);

  // ---- a start from a file
  const uploads = path.join(harness, 'uploads', '.new', 'form-0002');
  const theirs = { ...form, name: 'Anna', idea: 'Anna, with a red scarf', start: 'refine', from: 'I made it in Blockbench', pending: 'form-0002' };
  await refused('from a file, with none', () => parseNewModel({ ...theirs, attachments: ['20261224-100000-scarf.png'] }), 400, 'attach the one file the model starts from (.glb, .vrm, .fbx, .blend)');
  await refused('…with two', () => parseNewModel({ ...theirs, attachments: ['a.glb', 'b.blend'] }), 400, 'attach the one file');
  await refused('…that does not say where it is from', () => parseNewModel({ ...theirs, from: ' ', attachments: ['a.glb'] }), 400, 'say where the file is from');
  put(path.join(uploads, '20261224-100000-anna.glb'), 'their glb');
  put(path.join(uploads, '20261224-100001-scarf.png'), 'png');
  let sentSoFar = told().length;
  const anna = await newModel(parseNewModel({ ...theirs, attachments: ['20261224-100000-anna.glb', '20261224-100001-scarf.png'] }), recipe);
  let words = await heard(sentSoFar + 1);
  const annaFile = path.join(models, 'anna', 'source', 'anna.glb');
  check('from a file: a copy of it is in source/, round 1 says so, and it is free', anna.view.start === 'refine' && readFileSync(annaFile, 'utf8') === 'their glb' && anna.view.jobs.prices.length === 0 && anna.view.jobs.spent === 0 && anna.view.jobs.cap === 10);
  check('…Alma makes it ready first: its path, where it is from in their words, the picture apart, then the Modeler', words.includes(`The file it starts from is ${annaFile}`) && words.includes('“I made it in Blockbench”') && words.includes('"A start from a file"') && words.includes('`modeler · Anna · anna`')
    && words.includes(`attached reference pictures or files, in the model's source/: ${path.join(models, 'anna', 'source', 'scarf.png')}.`), words);

  check('…and kept in the model, for a message that is lost and for model.py base', JSON.stringify(json(path.join(models, 'anna', 'start.json'))) === JSON.stringify({ file: 'source/anna.glb', from: 'I made it in Blockbench' }));
  sentSoFar = told().length;
  await askAgain('anna', recipe);
  words = await heard(sentSoFar + 1);
  check('…Ask Alma to go on says the file and where it is from once more', words.includes(annaFile) && words.includes('“I made it in Blockbench”') && words.includes('"A start from a file"'), words);
  py('base', 'anna', '--from', annaFile);
  check('…and base writes the words into the provenance', json<{ base: { provenance: { from?: string } } }>(path.join(models, 'anna', 'bench', 'cast', 'C01-anna', 'model', 'source', 'anna-base.json')).base.provenance.from === 'I made it in Blockbench');
  const stuck = put(path.join(harness, 'uploads', '.new', 'form-0003', '20261224-100000-bert.glb'), 'glb');
  chmodSync(stuck, 0o000);
  sentSoFar = told().length;
  await newModel(parseNewModel({ ...theirs, name: 'Bert', pending: 'form-0003', attachments: ['20261224-100000-bert.glb'] }), recipe);
  words = await heard(sentSoFar + 1);
  chmodSync(stuck, 0o600);
  check('a file that could not be put into source/: where it is and where it is from are said all the same, and kept', words.includes(`The file it starts from is ${stuck}`) && words.includes('could not be put into') && words.includes('“I made it in Blockbench”') && json<{ file: string }>(path.join(models, 'bert', 'start.json')).file === stuck, words);

  // ---- names in another alphabet
  const { latin, LATIN } = await import('../src/lib/latin');
  check('letters in Latin: Cyrillic, typed or taken apart as the Mac does, Greek, accents; one with no such letter goes', latin('Мой пекарь') === 'Moy pekar' && latin('Йордан Щърбев'.normalize('NFD')) === 'Yordan Shtarbev' && latin('Кръстьо') === 'Krastyo' && latin('Ψαράς Zoë Łódź') === 'Psaras Zoe Lodz' && latin('Grumpy baker 2') === 'Grumpy baker 2');
  const table = spawnSync(pythonBin(), ['-c', 'import json, sys; sys.path.insert(0, sys.argv[1]); import model; print(json.dumps([model.LATIN, model.latin("Мой ПЕКАРЬ Щ Zoë 面")]))', path.join(STUDIO, 'tools', 'blender')], { encoding: 'utf8' });
  check('…the same letters in model.py', JSON.stringify(JSON.parse(table.stdout)) === JSON.stringify([LATIN, latin('Мой ПЕКАРЬ Щ Zoë 面')]), table.stderr);
  const pekar = await newModel(parseNewModel({ ...form, name: 'Мой пекарь' }), recipe);
  check('a character named in Cyrillic: its folder in plain letters, its own name on every page', pekar.view.id === 'moy-pekar' && pekar.view.name === 'Мой пекарь' && 'MOY_PEKAR' in json<{ cast: object }>(path.join(models, 'moy-pekar', 'bench', 'previz', 'film.json')).cast && /^ok: moy-pekar Мой пекарь/.test(py('check', 'moy-pekar')));
  const zh = await newModel(parseNewModel({ ...form, name: '面包师' }), recipe);
  check('…in letters with no Latin ones: a folder all the same', zh.view.id === 'model' && zh.view.name === '面包师');
  const { saveUpload } = await import('../src/server/uploads');
  check('…an attached file keeps its name in plain letters', /-moy-pekar-2\.glb$/.test((await saveUpload('.new/form-0004', 'Мой пекарь (2).GLB', '', new Uint8Array([1]))).file));

  // ---- a generated start: nothing before the owner's press on its price
  const { generateStart } = await import('../src/server/workshop/view');
  const { falSettings } = await import('../src/server/fal');
  process.env.FAL_KEY = 'test-key-NOT-REAL';
  const fal = { ...falSettings(path.join(STUDIO, 'tools', 'fal', 'endpoints.json')), keySet: true };
  const starts = generateStart(fal);
  const listed = (kind: string) => fal.endpoints.find((e) => e.kind === kind && e.isDefault)!;
  check('its price a try, from words and from a picture, is the switched-on services\' own', starts.text?.eur === listed('3d-text').usd! * fal.eurPerUsd && starts.image?.eur === listed('3d-image').usd! * fal.eurPerUsd && starts.text.service === listed('3d-text').label && !starts.why, starts);
  check('…with no key, or no such service on, the form says why it cannot be made', /needs a key of fal\.ai/.test(generateStart({ ...fal, keySet: false }).why ?? '') && /switched on/.test(generateStart({ ...fal, endpoints: [] }).why ?? ''));
  sentSoFar = told().length;
  const cook = await newModel(parseNewModel({ ...form, name: 'Cook', idea: 'a cook with a flat cap', start: 'generate' }), recipe);
  words = await heard(sentSoFar + 1);
  check('generated: the model is made and nobody is sent, Alma quotes it and leaves the go to the page', cook.view.start === 'generate' && words.includes('"A generated start"') && words.includes('send nobody yet') && !words.includes('Send one background sub-agent') && words.includes('a yes in the thread is none'), words);
  const cookDir = path.join(models, 'cook');
  const bench = path.join(cookDir, 'bench');
  const noKey: NodeJS.ProcessEnv = { ...process.env, HARNESS_APP: root };
  for (const k of Object.keys(noKey)) if (k === 'FAL_KEY' || k.startsWith('HARNESS_FAL_')) delete noKey[k];
  const generate = (...args: string[]) => spawnSync(pythonBin(), [path.join(STUDIO, 'tools', 'blender', 'generate.py'), ...args], { cwd: STUDIO, encoding: 'utf8', env: noKey });
  const quoted = generate('quote', bench, '--cid', 'C01', '--prompt', 'a cook with a flat cap', '--go', 'they said yes in the chat');
  check('…generate.py quotes it in the bench, and waits, whatever its command says covers it', quoted.status === 0 && quoted.stdout.includes('waits for the go on GO-FAL-C01-model-1'), [quoted.stdout, quoted.stderr]);
  const cookView = (await workshopView('cook'))!;
  const [job] = cookView.jobs.prices;
  check('the price is on the model\'s page, with what it buys and what the model has spent', cookView.jobs.prices.length === 1 && job.quote === 'C01-model-1' && job.kind === 'model' && job.service === listed('3d-text').label && Math.abs(job.eur - starts.text!.eur) < 0.001
    && !!job.words?.includes('a cook with a flat cap') && job.budget.spent === 0 && job.budget.cap === 10 && !job.budget.over && (await workshopList()).models.find((m) => m.id === 'cook')?.paid?.n === 1, job);
  await refused('Ask Alma to go on, while the price waits', () => askAgain('cook', recipe), 409, 'It waits for your yes or no');
  const cards = path.join(bench, 'review', 'cards.json');
  const cardOf = () => json<{ sections: { cards: { id: string; answer?: unknown }[] }[] }>(cards).sections[0].cards[0];
  type Go = Parameters<typeof press>[1];
  const go = (body: object, headers?: Record<string, string>, model = 'cook') => press('go', body as Go, headers, model);
  sentSoFar = told().length;
  const logged = log().length;
  const sentDir = path.join(bench, 'fal', 'sent');
  mkdirSync(sentDir, { recursive: true });
  const claim = put(path.join(sentDir, 'C01-model-1.1'), '');
  generate('quote', bench, '--cid', 'C01', '--prompt', 'a cook again');
  const warned = (await workshopView('cook'))!.jobs.prices;
  check('a job that may have been paid for and lost: the next price says so, and the first has no such words', warned.length === 1 && warned[0].quote === 'C01-model-2' && warned[0].lost === 'C01-model-1' && job.lost === undefined, warned.map((x) => [x.quote, x.lost]));
  rmSync(claim);
  rmSync(path.join(bench, 'fal', 'quotes', 'C01-model-2.json'));
  { const d = json<{ sections: { cards: { id: string }[] }[] }>(path.join(bench, 'review', 'cards.json')); d.sections[0].cards = d.sections[0].cards.filter((c) => c.id !== 'GO-FAL-C01-model-2'); put(path.join(bench, 'review', 'cards.json'), d); }
  const asked = { card: job.card, sum: job.sum, yes: true };
  check('a go that is no click: 403, logged, nothing on the card', (await go(asked, {})).status === 403 && cardOf().answer === undefined && log().length === logged + 1 && log().at(-1)!.what === 'job' && log().at(-1)!.decision === 'refused');
  check('…for something else than the page showed, or for no such job: refused', (await go({ ...asked, sum: `sha256:${'0'.repeat(64)}` })).status === 409 && (await go({ ...asked, sum: undefined })).status === 409 && (await go({ ...asked, card: 'GO-FAL-C01-model-9' })).status === 404 && (await go({ yes: true })).status === 404 && cardOf().answer === undefined);
  const quoteFile = path.join(bench, 'fal', 'quotes', 'C01-model-1.json');
  const quotedText = readFileSync(quoteFile, 'utf8');
  type Q = { price: Record<string, unknown>; items: { input: Record<string, unknown> }[]; sealed: string; card: string };
  const changedQuote = async (change: (q: Q) => void) => { const q = JSON.parse(quotedText) as Q; change(q); writeFileSync(quoteFile, JSON.stringify(q)); const r = [(await workshopView('cook'))!.jobs.prices.length, (await go(asked)).status]; writeFileSync(quoteFile, quotedText); return r.join(); };
  check('…for a quote changed since it was asked, its price, its words or the text the page reads: not shown, and the press refused, nothing on the card', (await changedQuote((q) => { q.price.eur = 5; })) === '0,409'
    && (await changedQuote((q) => { q.items[0].input.prompt = 'x'.repeat(4000); })) === '0,409' && (await changedQuote((q) => { q.sealed = q.sealed.replace('flat cap', 'tall hat'); q.items[0].input.prompt = String(q.items[0].input.prompt).replace('flat cap', 'tall hat'); })) === '0,409'
    && (await changedQuote((q) => { (q as unknown as { jobs: { state: string }[] }).jobs[0].state = 'done'; })) === '0,409' && (await changedQuote((q) => { q.card = 'GO-FAL-C01-model-2'; })) === '0,409' && cardOf().answer === undefined);
  const spend = path.join(bench, 'spend.md');
  const unspent = readFileSync(spend, 'utf8');
  writeFileSync(spend, `${unspent}| 2026-12-24 | 2 Characters | fal.ai · Tripo | abc | 1 request | $10.60 | $10.60 (€9.90) | x | y | z |\n| 2026-12-24 | 5 | Higgsfield | abc | 1 | 1 | $50 | x | y | z |\n`);
  const late = (await workshopView('cook'))!.jobs.prices[0];
  const past = await go(asked);
  check('…once it would take the model past its limit, though its price did not say so: the page shows what is spent now, the yes is refused', late.budget.spent === 9.9 && late.budget.over && !late.budget.said && past.status === 409 && (past.body.error ?? '').includes('past its limit') && cardOf().answer === undefined, [late, past]);
  writeFileSync(spend, unspent);
  const elsewhere = path.join(root, 'elsewhere.json');
  writeFileSync(elsewhere, readFileSync(cards));
  rmSync(cards);
  symlinkSync(elsewhere, cards);
  check('…on a cards file that is a link out of the model: not a job of it', (await workshopView('cook'))!.jobs.prices.length === 0 && (await go(asked)).status === 404);
  rmSync(cards);
  writeFileSync(cards, readFileSync(elsewhere));
  check('…and the tool still waits', generate('run', bench, '--quote', 'C01-model-1').status === 3 && told().length === sentSoFar);
  const yes = await go(asked);
  words = await heard(sentSoFar + 1);
  check('the go: written on the card, logged, off the page', yes.status === 200 && cardOf().answer === true && yes.body.view?.jobs.prices.length === 0 && log().at(-1)!.what === 'job' && log().at(-1)!.decision === 'clicked' && log().at(-1)!.quote === 'C01-model-1' && log().at(-1)!.sum === job.sum && log().at(-1)!.yes === true, yes);
  check('…Alma is told to run that one quote, then to send the Modeler', words.includes(`generate.py run "${bench}" --quote C01-model-1`) && /model-go/.test(words) && words.includes('for this one quote') && words.includes('`modeler · Cook · cook`'), words);
  const pressLog = readFileSync(approvalsLog(), 'utf8');
  // ---- after the yes: what became of it, from the quote's own file and what a run leaves
  const jobLines = async () => (await workshopView('cook'))!.jobs.answered.map((j) => [j.quote, j.state, j.why ?? ''].join(' · '));
  const given = (await workshopView('cook'))!.jobs.answered[0];
  check('a job said yes to stays as a line, with when: given, and not sent yet', given.state === 'given' && given.eur === job.eur && given.at === log().at(-1)!.at && given.service === job.service, given);
  sentSoFar = told().length;
  const again1 = await press('tell', { card: job.card } as Go, undefined, 'cook');
  check('Tell Alma again: the same message once more, and nothing else written', again1.status === 200 && (await heard(sentSoFar + 1)) === words && cardOf().answer === true && (await press('tell', { card: 'GO-FAL-C01-model-9' } as Go, undefined, 'cook')).status === 409);
  const afterYes = readFileSync(quoteFile, 'utf8');
  type Run = { jobs: Record<string, unknown>[]; price: Record<string, unknown> };
  const states: string[] = [];
  const asRun = async (change: (q: Run) => void) => { const q = JSON.parse(afterYes) as Run; change(q); writeFileSync(quoteFile, JSON.stringify(q)); states.push((await jobLines()).join()); writeFileSync(quoteFile, afterYes); };
  await asRun((q) => { q.jobs[0].state = 'submitted'; });
  await asRun((q) => { q.jobs[0].state = 'done'; q.jobs[0].finished = '2026-12-24T10:00:00Z'; });
  await asRun((q) => { Object.assign(q.jobs[0], { state: 'failed', error_type: 'x', error: 'no mesh' }); });
  await asRun((q) => { Object.assign(q.jobs[0], { state: 'failed', error_type: 'service_unavailable', error: 'x' }); });
  await asRun((q) => { q.jobs[0].state = 'unknown'; });
  await asRun((q) => { q.price.eur = 5; });
  check('…being made, made, failed in plain words, nobody knows, changed after the yes', JSON.stringify(states) === JSON.stringify(['C01-model-1 · making · ', 'C01-model-1 · done · ', 'C01-model-1 · failed · fal.ai said: no mesh', 'C01-model-1 · failed · The service was too busy.',
    'C01-model-1 · unknown · ', 'C01-model-1 · changed · It changed after your yes, so it will not run.']), states);
  const crafted = async (change: (q: Run & { items: unknown[] }) => void) => { const q = JSON.parse(afterYes) as Run & { items: unknown[] }; change(q); writeFileSync(quoteFile, JSON.stringify(q)); const r = (await workshopView('cook'))!.jobs; writeFileSync(quoteFile, afterYes); return r; };
  const three = (...s: string[]) => (q: Run & { items: unknown[] }) => { q.items = [q.items[0], q.items[0], q.items[0]]; q.price.per_item_usd = [0.1, 0.2, 0.4]; q.price.eur_per_usd = 1; q.jobs = s.map((x, i) => ({ item: i + 1, state: x, ...(x === 'failed' ? { error: 'no' } : {}) })); };
  const [part, cut, halfway] = [await crafted(three('done', 'failed', 'done')), await crafted(three('done', 'unknown', 'quoted')), await crafted(three('done', 'quoted', 'quoted'))].map((x) => x.answered[0]);
  check('a batch is told by its items: one of three failed, one lost, one stopped partway, each with what it comes to', part.state === 'failed' && JSON.stringify(part.batch) === JSON.stringify({ of: 3, made: 2, failed: 1, lost: 0, unsent: 0, madeEur: 0.5, lostEur: 0 })
    && cut.state === 'unknown' && JSON.stringify(cut.batch) === JSON.stringify({ of: 3, made: 1, failed: 0, lost: 1, unsent: 1, madeEur: 0.1, lostEur: 0.2 }) && halfway.state === 'making' && halfway.batch?.made === 1 && given.batch === undefined, [part, cut, halfway]);
  check('…one with broken jobs is changed, never made', (await crafted((q) => { q.jobs = []; })).answered[0].state === 'changed' && (await crafted((q) => { q.jobs[0].state = 'splendid'; })).answered[0].state === 'changed');
  put(claim, '');
  const going = await jobLines();
  utimesSync(claim, 1, 1);
  const gone = (await workshopView('cook'))!.jobs;
  rmSync(claim);
  check('…a request that a command took a moment ago is being made; one from long ago is lost, and counted as spent before the tools write it down', going.join().includes('making') && gone.answered[0].state === 'unknown' && Math.abs(gone.spent - job.eur) < 0.001, [going, gone]);
  writeFileSync(spend, `${unspent}| 2026-12-24 | 2 Characters | fal.ai · Tripo | abc | 1 request | $10.60 | $10.60 (€9.90) | x | y | z |\n`);
  check('…one that would now go past the limit says why it will not run', (await jobLines()).join().includes('given · It would now take the model past its limit'));
  writeFileSync(spend, unspent);
  check('…now the tool may run it: only the key is missing', generate('run', bench, '--quote', 'C01-model-1').status === 4);
  writeFileSync(approvalsLog(), pressLog.split('\n').filter((l) => !l.includes('"what":"job"')).join('\n'));
  const unpressed = generate('run', bench, '--quote', 'C01-model-1');
  check('…but not on the card\'s answer alone: without the press in the log it waits', unpressed.status === 3 && unpressed.stderr.includes('no press on the model\'s page stands behind'), unpressed.stderr);
  writeFileSync(approvalsLog(), pressLog);
  check('…a second press: answered already', (await go(asked)).status === 409);
  check('…and it is no approval', (await clicks()).every((c) => c.model !== 'cook'));
  sentSoFar = told().length;
  await askAgain('cook', recipe);
  words = await heard(sentSoFar + 1);
  check('Ask Alma to go on after the go: run what has it, or send the Modeler, or quote', words.includes('a quote with the go and no file yet is run') && words.includes('`modeler · Cook · cook`') && words.includes('"A generated start"'), words);
  generate('quote', bench, '--cid', 'C01', '--prompt', 'a cook with a tall hat');
  sentSoFar = told().length;
  const second = (await workshopView('cook'))!.jobs.prices[0];
  check('…a try after it waits beside what became of the first', (await jobLines()).length === 1 && (await workshopView('cook'))!.jobs.prices.length === 1);
  const no = await go({ card: second.card, sum: second.sum, yes: false });
  words = await heard(sentSoFar + 1);
  check('No: the card is closed without a go, the tool will not run it, and Alma asks what instead', no.status === 200 && second.quote === 'C01-model-2' && (cardOf().answer as { option?: string }).option === 'no' && generate('run', bench, '--quote', 'C01-model-2').status === 3
    && /model-no-go/.test(words) && words.includes('Do not quote it again by yourself'), [no, words]);
  generate('quote', bench, '--cid', 'C01', '--prompt', 'a third');
  const third = (await workshopView('cook'))!.jobs.prices[0];
  await go({ card: third.card, sum: third.sum, yes: true });
  const lostAt = async (ms: number) => { const q = JSON.parse(afterYes) as Run; Object.assign(q.jobs[0], { state: 'unknown', submitted: new Date(ms).toISOString() }); writeFileSync(quoteFile, JSON.stringify(q)); const r = (await jobLines()).join(); writeFileSync(quoteFile, afterYes); return r; };
  check('a yes to a price quoted before a job was lost says nothing of that job, as the prices of one round do; one quoted after it takes its place', (await lostAt(Date.now() + 60_000)).includes('C01-model-1 · unknown') && !(await lostAt(Date.now() - 3_600_000)).includes('C01-model-1'));
  await discard('cook', true);
  check('a discarded model asks for nothing', (await workshopView('cook'))!.jobs.prices.length === 0);
  for (const x of ['anna', 'bert', 'moy-pekar', 'model', 'cook']) rmSync(path.join(models, x), { recursive: true });

  // ---- the presses in the chat
  const label = (t: string) => { const a = parseHarnessAction(t); return a && actionLabel(a); };
  check('each press reads as one line in the chat', label('<harness-action kind="new-model" model="x" name="Grumpy &quot;B&quot;"/> x') === 'You started a new model · Grumpy "B"'
    && label('<harness-action kind="model-notes" model="x" name="Baker" v="1" round="2"/> x') === 'You gave notes on Baker v1 · round 2' && label('<harness-action kind="model-again" name="Baker" round="2"/>') === 'You asked Alma to go on with Baker · round 2' && label('<harness-action kind="model-discarded" name="Baker"/>') === 'You discarded Baker'
    && label('<harness-action kind="model-voices" name="Baker" round="r1"/>') === 'You asked for voices for Baker');
  console.log(`\nworkshop-test: all ${checks} checks passed`);
}

main().then(() => { rmSync(root, { recursive: true, force: true }); process.exit(0); }, (e: unknown) => { console.error(e); rmSync(root, { recursive: true, force: true }); process.exit(1); });
