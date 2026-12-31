// npx tsx scripts/workshop-assistant-test.ts
// "Let my assistant approve for me" (src/server/workshop/assistant.ts, `model.py approve`) on a temp library, with the
// studio's own model.py: the switch is off until the owner's click, which only a page can send and which is logged; the
// command is refused while it is off, for a sum, a version or a check that is not right, for a warning or a failure without a reason,
// without a word on what was looked at, and in a shell of the app's own agents; then the approval is named for what it is,
// on the page, the list, for casting and in the bell. An approval, a switch or a log line written by hand opens nothing. Take it back: the version waits for
// the owner again and no assistant approves it a second time. The owner's own approvals, old files too, stay as they were.
// What stands against approving is one rule in the app and in model.py: studio/tools/blender/fixtures/against-approving.json.
// The temp folder is deleted after.
import { AsyncLocalStorage } from 'node:async_hooks';
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { appendFileSync, existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, realpathSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';

// Next's server sets this before any of its modules load; the routes below run in a stand-in request scope
(globalThis as { AsyncLocalStorage?: unknown }).AsyncLocalStorage = AsyncLocalStorage;

const root = realpathSync(mkdtempSync(path.join(os.tmpdir(), 'workshop-assistant-test-')));
const STUDIO = path.resolve('studio');
const library = path.join(root, 'assets', 'library');
const harness = path.join(root, 'harness');
mkdirSync(library, { recursive: true });
Object.assign(process.env, { HARNESS_FILM_REPO: STUDIO, HARNESS_DRIVE_ROOT: path.join(root, 'assets'), HARNESS_LIBRARY: library, HARNESS_DIR: harness, HARNESS_ALMA_DRYRUN: '1', HARNESS_NO_CUT_WATCH: '1', PYTHONDONTWRITEBYTECODE: '1' });
for (const k of ['MOCK', 'HARNESS_AGENT']) delete process.env[k];

let checks = 0;
function check(what: string, ok: boolean, got?: unknown): void {
  checks++;
  if (!ok) { console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got).slice(0, 900)}`}`); throw new Error(`failed: ${what}`); }
  console.log(`ok · ${what}`);
}
const put = (file: string, data: unknown = 'x'): string => { mkdirSync(path.dirname(file), { recursive: true }); writeFileSync(file, typeof data === 'string' ? data : JSON.stringify(data)); return file; };
const json = <T = Record<string, unknown>>(file: string): T => JSON.parse(readFileSync(file, 'utf8')) as T;
const lines = (file: string): Record<string, unknown>[] => (existsSync(file) ? readFileSync(file, 'utf8').trim().split('\n').filter(Boolean).map((l) => JSON.parse(l) as Record<string, unknown>) : []);
const sum = (file: string): string => `sha256:${createHash('sha256').update(readFileSync(file)).digest('hex')}`;

interface Approval { v: number; at: string; by: string; name?: string; looked?: string; despite?: object[] }
interface Meta { approvals: Approval[]; taken_back?: { v: number; name: string; despite?: object[] }[]; rounds: Record<string, unknown>[]; tags?: string[] }
const GATES = ['import', 'rig', 'face', 'scene'];
const LOOKED = 'the turntable, the four sides and every check';

async function main(): Promise<void> {
  const { pythonBin } = await import('../src/server/config');
  const lib = await import('../src/lib/workshop');
  const { workshopList, workshopView } = await import('../src/server/workshop/view');
  const { castReady } = await import('../src/server/workshop/ready');
  const { approvalsLog } = await import('../src/server/workshop/click');
  const { assistantFile, assistantNow } = await import('../src/server/workshop/assistant');
  const { cleanAdd } = await import('../src/lib/bell');
  const { workAsyncStorage } = await import('next/dist/server/app-render/work-async-storage.external');
  const listRoute = await import('../src/app/api/workshop/route');
  const actRoute = await import('../src/app/api/workshop/[id]/[act]/route');
  const scoped = <T>(fn: () => T): T => workAsyncStorage.run({ route: '/api/workshop', forceStatic: true } as never, fn) as T;

  const tool = (args: string[], env: Record<string, string> = {}) => {
    const r = spawnSync(pythonBin(), [path.join(STUDIO, 'tools', 'blender', 'model.py'), ...args], { cwd: STUDIO, encoding: 'utf8', env: { ...process.env, ...env } });
    return { code: r.status, said: `${r.stdout}${r.stderr}`.trim() };
  };
  const py = (...args: string[]) => { const r = tool(args); if (r.code !== 0) throw new Error(`model.py ${args.join(' ')}: ${r.said}`); return r.said; };
  const dirOf = (id: string): string => path.join(library, 'models', id);
  const metaFile = (id: string): string => path.join(dirOf(id), 'meta.json');
  const meta = (id: string): Meta => json<Meta>(metaFile(id));
  const log = () => lines(approvalsLog());

  /** The model's next version, written as publish and review_sheet.py leave it, then handed in. */
  const handIn = (id: string, v: number, o: { gates?: Record<string, string>; stats?: object[]; asked?: string; noSheet?: boolean } = {}) => {
    py('next', id, ...(o.asked ? ['--asked', o.asked] : []));
    const at = path.join(dirOf(id), `v${v}`);
    put(path.join(at, `${id}-model-v${v}.blend`), `blend ${v}`);
    put(path.join(at, 'model.json'), { id, name: 'Grumpy Baker', version: v, made: '2026-12-31', height: 1.1, style: { id: 'cute', version: 2 }, provenance: { kind: 'built', by: 'modeler', base: null } });
    if (o.noSheet) { py('hand-in', id, '--no-sheet', 'the Mac was away'); return; }
    put(path.join(at, 'review', 'front.png'), `front ${v}`);
    if (o.stats) put(path.join(at, 'review', 'stats.json'), { schema: 1, gates: o.stats });
    put(path.join(at, 'review', 'index.json'), {
      schema: 1, id, version: v, gates: o.gates ?? Object.fromEntries(GATES.map((k) => [k, 'pass'])),
      made_from: { [`${id}-model-v${v}.blend`]: sum(path.join(at, `${id}-model-v${v}.blend`)), 'model.json': sum(path.join(at, 'model.json')) },
      items: [{ key: 'stills', title: 'Four sides', files: [{ file: 'front.png', kind: 'image', label: 'front' }] }],
    });
    py('hand-in', id);
  };
  const make = (id: string, type = 'character') => py('new', id, '--name', 'Grumpy Baker', '--type', type, '--style', 'cute', '--asked', 'A grumpy baker');
  const filesOf = async (id: string, v: number): Promise<string> => (await workshopView(id))!.versions.find((x) => x.v === v)!.files!;
  const approve = async (id: string, v: number, o: { files?: string; looked?: string; despite?: string[]; env?: Record<string, string> } = {}) =>
    tool(['approve', id, '--v', String(v), '--files', o.files ?? (await filesOf(id, v)), '--looked', o.looked ?? LOOKED, ...(o.despite ?? []).flatMap((d) => ['--despite', d])], o.env);

  const PAGE = { host: 'localhost:8800', origin: 'http://localhost:8800', referer: 'http://localhost:8800/workshop', 'sec-fetch-site': 'same-origin', 'sec-fetch-mode': 'cors', 'user-agent': 'Safari', cookie: 'hh_auth=secret' };
  const flip = async (body: unknown, headers: Record<string, string> = PAGE) => {
    const r = await scoped(() => listRoute.PUT(new Request('http://localhost:8800/api/workshop', { method: 'PUT', body: JSON.stringify(body), headers })));
    return { status: r.status, body: (await r.json()) as { on?: boolean; name?: string; error?: string } };
  };
  const press = async (id: string, button: string, given: object, headers: Record<string, string> = PAGE) => {
    const r = await scoped(() => actRoute.POST(new Request(`http://localhost:8800/api/workshop/${id}/${button}`, { method: 'POST', body: JSON.stringify(given), headers }), { params: Promise.resolve({ id, act: button }) } as never));
    return { status: r.status, body: (await r.json()) as { error?: string; view?: NonNullable<Awaited<ReturnType<typeof workshopView>>> } };
  };
  const row = async (id: string) => (await workshopList()).models.find((m) => m.id === id)!;

  // ---- one rule: what stands against approving
  const cases = json<{ cases: { what: string; index?: unknown; stats?: unknown; record?: object; no_sheet?: string; against: string | null }[] }>(path.join(STUDIO, 'tools', 'blender', 'fixtures', 'against-approving.json')).cases;
  make('case');
  handIn('case', 1);
  const caseMeta = meta('case');
  for (const c of cases) {
    const at = path.join(dirOf('case'), 'v1');
    rmSync(path.join(at, 'review'), { recursive: true, force: true });
    put(path.join(at, 'model.json'), c.record ?? {});
    for (const [key, name] of [['index', 'index.json'], ['stats', 'stats.json']] as const) if (key in c) put(path.join(at, 'review', name), c[key]);
    put(metaFile('case'), { ...caseMeta, rounds: [{ ...caseMeta.rounds[0], ...(c.no_sheet ? { no_sheet: c.no_sheet } : {}) }] });
    const v = (await workshopView('case'))!.versions[0];
    const said = lib.againstApproving({ gates: v.gates, sheet: !!v.items, noSheet: v.noSheet }) ?? null;
    check(`against approving, as model.py has it · ${c.what}: ${c.against ?? 'nothing'}`, said === c.against, said);
  }
  rmSync(dirOf('case'), { recursive: true });

  // ---- off by default, and only a page's click turns it on
  const id = 'grumpy-baker';
  make(id);
  handIn(id, 1);
  check('the switch is off until the owner turns it on', JSON.stringify((await workshopList()).assistant) === JSON.stringify({ on: false, name: '' }) && !existsSync(assistantFile()));
  const notLet = async (what: string, model = id, v = 1) => {
    const was = readFileSync(metaFile(model), 'utf8');
    const n = log().length;
    const r = await approve(model, v);
    check(`${what}: model.py approve is refused in one line, nothing written`, r.code === 1 && /^refused: nobody lets an assistant approve here/.test(r.said) && !r.said.includes('\n') && readFileSync(metaFile(model), 'utf8') === was && log().length === n, r);
  };
  await notLet('off');
  for (const [what, headers] of [['curl', { host: 'localhost:8800' }], ['same-origin alone', { 'sec-fetch-site': 'same-origin' }], ['another page', { ...PAGE, origin: 'http://evil.example' }]] as const) {
    const r = await flip({ on: true, name: 'Robin' }, headers);
    check(`turned on without a click · ${what}: 403, logged as refused, still off`, r.status === 403 && log().at(-1)!.decision === 'refused' && log().at(-1)!.what === 'assistant' && !existsSync(assistantFile()) && !(await assistantNow()).on, r);
  }
  await notLet('after those');
  for (const [what, name] of [['no name', undefined], ['blanks', '   '], ['no letter', '!!'], ['too long', 'x'.repeat(41)], ['not a word', { a: 1 }], ['an invisible sign', 'Ro‮bin']] as const) check(`on, with ${what}: 400, still off`, (await flip({ on: true, name })).status === 400 && !(await assistantNow()).on);
  put(assistantFile(), { on: true, name: 'Robin', at: '2026-12-31T05:00:00Z' });
  check('its file written by hand: off, on the page too', !(await workshopList()).assistant.on);
  await notLet('…and');
  rmSync(assistantFile());
  appendFileSync(approvalsLog(), `${JSON.stringify({ at: '2026-12-31T05:00:00Z', model: '', v: null, what: 'assistant', on: true, name: 'Robin', decision: 'clicked', origin: {} })}\n`);
  check('a line in the log alone: off', !(await assistantNow()).on);
  await notLet('…and');
  rmSync(approvalsLog());

  let sw = await flip({ on: true, name: '  Robin   B. ' });
  const clicked = log().at(-1)!;
  check('the owner\'s click: on, by its name on one line, logged with where it came from and no cookie', sw.status === 200 && sw.body.on === true && sw.body.name === 'Robin B.' && clicked.decision === 'clicked' && clicked.on === true && clicked.name === 'Robin B.' && !JSON.stringify(clicked).includes('secret') && (clicked.origin as Record<string, string>)['sec-fetch-site'] === 'same-origin', [sw, clicked]);
  put(assistantFile(), { ...(json(assistantFile()) as object), name: 'Somebody Else' });
  check('another name written into the file: off', !(await assistantNow()).on);
  await notLet('…and');
  sw = await flip({ on: true, name: 'Robin' });
  check('the switch turned nothing else: v1 waits for the owner', (await workshopView(id))!.waits && meta(id).approvals.length === 0);

  // ---- what is refused while it is on
  const no = async (what: string, r: { code: number | null; said: string }, said: RegExp, model = id) => {
    check(`${what}: refused in one line, nothing approved`, r.code === 1 && said.test(r.said) && !r.said.includes('\n') && !meta(model).approvals.some((a) => a.by === 'assistant') && !log().some((l) => l.decision === 'approved'), r);
  };
  await no('another sum', await approve(id, 1, { files: `sha256:${'0'.repeat(64)}` }), /not the version of that sum/);
  await no('nothing looked at', await approve(id, 1, { looked: '  ' }), /--looked says what you looked at/);
  await no('a version that is not handed in', await approve(id, 2, { files: 'x' }), /v2 is not handed in/);
  await no('in a shell of the app\'s own agents', await approve(id, 1, { env: { HARNESS_AGENT: 'app' } }), /not for the app's own agents/);
  const front = path.join(dirOf(id), 'v1', 'review', 'front.png');
  const wasFront = readFileSync(front, 'utf8');
  put(front, 'another picture');
  await no('files changed since the hand-in', await approve(id, 1), /not what was handed in/);
  put(front, wasFront);
  for (const [what, o, said] of [['a check that did not run', { gates: { import: 'pass', rig: 'pass', face: 'not_run', scene: 'pass' } }, /Not checked: Face/], ['no review sheet', { noSheet: true }, /no review sheet/]] as const) {
    const other = `other-${what.replace(/\W+/g, '-')}`;
    make(other);
    handIn(other, 1, o);
    await no(what, await approve(other, 1), said, other);
    await no(`${what}, with a reason`, await approve(other, 1, { despite: ['Rig: it looks fine to me'] }), /No reason answers that/, other);
    const v = (await workshopView(other))!.versions[0];
    check('…and the page warns the owner of the same, whose own yes it still is', (await approve(other, 1)).said.endsWith(lib.againstApproving({ gates: v.gates, sheet: !!v.items, noSheet: v.noSheet })!) && (await press(other, 'approve', { v: 1, files: v.files })).status === 200);
  }

  // a check that failed, as a frog's whose eyes sit too high to look at a cup under its chin: the number is said with it
  const frog = 'high-eyes';
  make(frog);
  handIn(frog, 1, { gates: { import: 'pass', rig: 'pass', face: 'pass', scene: 'fail' }, stats: [{ key: 'scene', title: 'Figure check', result: 'fail', failed: ['look.cup_angle'], measures: [{ name: 'look.cup_angle', value: 30.2, limit: '<= 5 deg', state: 'fail' }] }] });
  const CUP = 'Figure check: look.cup_angle 30.2 (wanted <= 5 deg)';
  const f0 = await approve(frog, 1);
  check('a failed check without a reason: refused, and it is printed as a failure', f0.code === 1 && /not answered/.test(f0.said) && f0.said.endsWith(`\n- FAILED ${CUP}`) && !meta(frog).approvals.length, f0);
  const f1 = await approve(frog, 1, { despite: ['look.cup_angle: no scene has a cup under its chin'] });
  check('…with its reason: approved, and called a failure in the file, the log and on the page', f1.code === 0 && [meta(frog).approvals[0].despite, log().at(-1)!.despite, (await workshopView(frog))!.versions[0].forYou?.despite].every((x) => JSON.stringify(x) === JSON.stringify([{ result: 'fail', said: CUP, reason: 'no scene has a cup under its chin' }])) && (await castReady(frog))?.ready === true, f1);

  check('…the bell says that a check failed', readdirSync(path.join(harness, 'bell-inbox')).some((f) => json<{ title: string }>(path.join(harness, 'bell-inbox', f)).title === 'Robin approved Grumpy Baker v1 for you, with a failed check'));

  // a harmless warning, as a character with its arms down has: named with a reason, or refused
  const warned = 'arms-down';
  const POSE = 'not a T-pose (arms 35° down): no landmark proportions for this kept rig';
  make(warned);
  handIn(warned, 1, { gates: { import: 'warn', rig: 'pass', face: 'pass', scene: 'pass' }, stats: [{ key: 'import', title: 'Import', result: 'warn', failed: [POSE], measures: [] }] });
  for (const [what, despite, said] of [['a warning without a reason', [], /^refused: one thing the checks found is not answered/], ['a warning named, and no reason', ['not a T-pose'], /needs a reason/], ['a reason for a warning that is not there', ['not a T-pose: its arms hang', 'joint_collapse: fine'], /"joint_collapse: fine" names nothing/]] as const) {
    const r = await approve(warned, 1, { despite: [...despite] });
    check(`${what}: refused, the warning printed word for word, nothing approved`, r.code === 1 && said.test(r.said) && r.said.endsWith(`\n- Import: ${POSE}`) && !meta(warned).approvals.length && !log().some((l) => l.decision === 'approved' && l.model === warned), r);
  }
  const REASON = 'its arms hang slightly, the rig check passed';
  const despite = [{ result: 'warn', said: `Import: ${POSE}`, reason: REASON }];
  const dr = await approve(warned, 1, { despite: [`not a T-pose: ${REASON}`] });
  check('…with its reason: approved; the file, the log and the page have the warning and why it may stay', dr.code === 0 && [meta(warned).approvals[0].despite, log().at(-1)!.despite, (await workshopView(warned))!.versions[0].forYou?.despite].every((x) => JSON.stringify(x) === JSON.stringify(despite)) && (await castReady(warned))?.ready === true, [dr, (await workshopView(warned))!.versions[0].forYou]);
  check('…and kept when it is taken back', (await press(warned, 'take-back', { v: 1 })).status === 200 && JSON.stringify(meta(warned).taken_back?.[0].despite) === JSON.stringify(despite) && tool(['look', warned]).code === 0);
  // the rest reads the log and the bell from here on
  put(approvalsLog(), log().filter((l) => l.model !== warned && l.model !== frog).map((l) => `${JSON.stringify(l)}\n`).join(''));
  rmSync(path.join(harness, 'bell-inbox'), { recursive: true });

  // ---- approved, and said to be whose it is
  const r1 = await approve(id, 1);
  const a = meta(id).approvals[0];
  const last = log().at(-1)!;
  check('on, looked at, the right sum: approved, in the assistant\'s name', r1.code === 0 && r1.said === 'approved: grumpy-baker v1, by Robin for the user' && a.by === 'assistant' && a.name === 'Robin' && a.looked === LOOKED && a.v === 1, [r1, a]);
  check('…with a line in the log that calls it no click', last.by === 'assistant' && last.decision === 'approved' && last.name === 'Robin' && last.looked === LOOKED && last.files === (await filesOf(id, 1)) && last.model === id, last);
  let v = (await workshopView(id))!;
  check('…the page: approved for the owner, by whom, over what and when; ready for a film, nothing waits', JSON.stringify(v.versions[0].forYou) === JSON.stringify({ name: 'Robin', looked: LOOKED, at: a.at }) && v.versions[0].current && v.preset?.ready === true && !v.waits && !v.versions[0].noClick, v.versions[0]);
  check('…the list says so too, and casting takes it', (await row(id)).forYou === 'Robin' && !(await row(id)).notReady && !(await row(id)).waits && (await castReady(id))?.ready === true);
  const rings = readdirSync(path.join(harness, 'bell-inbox')).map((f) => cleanAdd(json(path.join(harness, 'bell-inbox', f))));
  check('…the bell: one quiet line that leads to the model', rings.length === 1 && typeof rings[0] === 'object' && rings[0].kind === 'info' && rings[0].title === 'Robin approved Grumpy Baker v1 for you' && rings[0].link === '/workshop/grumpy-baker', rings);
  const once = await approve(id, 1);
  check('a second time: refused, one line in the log', once.code === 1 && /approved already/.test(once.said) && log().filter((l) => l.decision === 'approved').length === 1, once);

  // ---- written by hand: nothing the log does not say
  const good = readFileSync(metaFile(id), 'utf8');
  const goodLog = readFileSync(approvalsLog(), 'utf8');
  const forged = async (what: string, said: RegExp, m?: (x: Meta) => void, l?: (x: Record<string, unknown>[]) => Record<string, unknown>[]) => {
    if (m) { const x = JSON.parse(good) as Meta; m(x); put(metaFile(id), x); }
    if (l) put(approvalsLog(), l(goodLog.trim().split('\n').map((s) => JSON.parse(s) as Record<string, unknown>)).map((x) => `${JSON.stringify(x)}\n`).join(''));
    const c = await castReady(id);
    check(`by hand · ${what}: not ready`, c?.ready === false && !!c.noClick && said.test(c.why ?? ''), c);
    put(metaFile(id), good);
    put(approvalsLog(), goodLog);
  };
  const isApproval = (x: Record<string, unknown>) => x.decision === 'approved';
  await forged('no line in the log', /no record that you let Robin approve v1/, undefined, (x) => x.filter((y) => !isApproval(y)));
  await forged('the approval written down as the owner\'s', /no click of yours/, (x) => { x.approvals = [{ v: 1, at: a.at, by: 'owner' }]; });
  await forged('a line under another name than the switch\'s', /no record/, undefined, (x) => x.map((y) => (isApproval(y) ? { ...y, name: 'Eve' } : y)));
  await forged('a line that says nothing of what was looked at', /no record/, undefined, (x) => x.map((y) => (isApproval(y) ? { ...y, looked: ' ' } : y)));
  await forged('a line that calls itself clicked', /no record/, undefined, (x) => x.map((y) => (isApproval(y) ? { ...y, decision: 'clicked' } : y)));
  await forged('a line from while the switch was off', /no record/, undefined, (x) => x.flatMap((y) => (isApproval(y) ? [{ ...clicked, on: false }, y] : [y])));
  await forged('a refused click on the switch before it', /no record/, undefined, (x) => x.map((y) => (y.what === 'assistant' ? { ...y, decision: 'refused' } : y)));
  await forged('other files', /other files/, undefined, (x) => x.map((y) => (isApproval(y) ? { ...y, files: 'sha256:0' } : y)));
  check('…as it was, it is ready', (await castReady(id))?.ready === true);

  // ---- turned off: what is approved stays, nothing new is
  sw = await flip({ on: false });
  check('off again by a click: its name is kept for the next time, what it approved stays approved', sw.body.on === false && sw.body.name === 'Robin' && log().at(-1)!.on === false && (await castReady(id))?.ready === true, sw);
  // meta.json's times are whole seconds, and a version handed in within the second of an approval does not wait
  await new Promise((done) => setTimeout(done, Math.max(0, Date.parse(meta(id).approvals.at(-1)!.at) + 1000 - Date.now())));
  handIn(id, 2, { asked: 'a rounder belly' });
  await notLet('off again', id, 2);
  await flip({ on: true, name: 'Robin' });
  const next = await approve(id, 2);
  check('on again: v2 is approved, and films get it', next.code === 0 && (await castReady(id))?.v === 2 && (await castReady(id))?.ready === true, [next, await castReady(id), meta(id)]);
  check('…v1, approved before: going back to it is the owner\'s own', /refused/.test((await approve(id, 1)).said) && (await castReady(id))?.v === 2);

  // ---- Take it back
  const back = async (n: unknown, headers?: Record<string, string>) => press(id, 'take-back', { v: n }, headers);
  let r = await back(2, { host: 'localhost:8800' });
  check('taken back without a click: 403, logged as refused, nothing changed', r.status === 403 && log().at(-1)!.what === 'back' && log().at(-1)!.decision === 'refused' && (await castReady(id))?.v === 2, r);
  for (const n of [1, 3, '2']) check(`taking back ${JSON.stringify(n)}, not the one an assistant approved last: 409, and it counts for nothing`, (await back(n)).status === 409 && log().at(-1)!.decision === 'not made' && (await castReady(id))?.ready === true && (await castReady(id))?.v === 2);
  r = await back(2);
  v = r.body.view!;
  check('Take it back: v2 waits for the owner again, films get v1 as before', r.status === 200 && v.waits && v.status === 'in review' && !v.versions[0].approved && !v.versions[0].forYou && v.preset?.v === 1 && v.preset.ready && v.versions[1].forYou?.name === 'Robin' && (await row(id)).waits, r.body.error ?? v);
  check('…who approved it, over what, is kept, and model.py reads the file as valid', meta(id).taken_back?.[0].v === 2 && meta(id).taken_back?.[0].name === 'Robin' && tool(['look', id]).code === 0);
  check('…look says whose yes it needs', /only the user can approve it: they took its approval back$/.test(tool(['look', id]).said));
  const twice = await back(2);
  check('…pressed again, from a page that has not read it yet: refused, and v1 is as ready as before', twice.status === 409 && log().at(-1)!.decision === 'not made' && (await castReady(id))?.v === 1 && (await castReady(id))?.ready === true, await castReady(id));
  make('somebody-else');
  handIn('somebody-else', 1);
  check('…and so it is after a refused one on another model', (await press('somebody-else', 'take-back', { v: 1 })).status === 409 && (await castReady(id))?.ready === true, await castReady(id));
  const again = await approve(id, 2);
  check('…the assistant cannot approve it a second time', again.code === 1 && /the user took the approval of v2 back/.test(again.said) && (await castReady(id))?.v === 1, again);
  appendFileSync(approvalsLog(), `${JSON.stringify({ ...log().filter(isApproval).at(-1)!, v: 2 })}\n`);
  check('…the owner can', (await press(id, 'approve', { v: 2, files: await filesOf(id, 2) })).status === 200 && meta(id).approvals.at(-1)!.by === 'owner' && (await castReady(id))?.ready === true && (await row(id)).forYou === undefined);
  check('…and their own is not the assistant\'s to take back', (await back(2)).status === 409 && (await castReady(id))?.v === 2);

  // ---- the owner's own click over an assistant's, and a model that was never theirs
  const two = 'grumpy-baker-2';
  make(two);
  handIn(two, 1);
  check('a new one, approved for the owner', (await approve(two, 1)).code === 0);
  check('…the owner presses Approve as well: it is theirs from then on, once', (await press(two, 'approve', { v: 1, files: await filesOf(two, 1) })).status === 200 && meta(two).approvals.length === 1 && meta(two).approvals[0].by === 'owner' && (await castReady(two))?.ready === true && (await press(two, 'approve', { v: 1, files: await filesOf(two, 1) })).status === 409, meta(two));
  const three = 'grumpy-baker-3';
  make(three);
  handIn(three, 1);
  await approve(three, 1);
  check('the only approval taken back: nothing is approved', (await press(three, 'take-back', { v: 1 })).body.view?.preset === undefined && (await castReady(three))?.ready === false);
  await press(three, 'discard', {});
  check('…such a model is not deleted: a film may have it', (await press(three, 'delete', {})).status === 409 && existsSync(metaFile(three)));
  check('…and a discarded one is not approved', (await approve(three, 1)).code === 1);

  console.log(`workshop-assistant-test: all ${checks} checks passed`);
}

main().then(() => rmSync(root, { recursive: true, force: true }), (e: unknown) => { rmSync(root, { recursive: true, force: true }); console.error(e); process.exit(1); });
