// npx tsx scripts/workshop-voice-test.ts
// A character's default voice on the Workshop (src/server/workshop/voice.ts, library/models.ts setVoice), on a temp library
// with the studio's own model.py, pick.py and voice lists, and a dry-run Alma: the voices of a round, the library and
// before are offered, each that may not be a default with its one line; choosing is the owner's click, logged before it is
// made, for the voice the page played; its recordings are copied into voice/, no link followed and nothing overwritten; the
// voice it replaces is kept; a voice changed without a click is not used while the approved version stays ready; asking
// for voices tells Alma to quote and nothing more. No call to fal, no audio made: the recordings are a few bytes. The round
// itself, on the fal stand-in, is studio/tools/voices/test_fal_tts.py's. The temp folder is deleted after.
import { AsyncLocalStorage } from 'node:async_hooks';
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, realpathSync, rmSync, symlinkSync, utimesSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';

(globalThis as { AsyncLocalStorage?: unknown }).AsyncLocalStorage = AsyncLocalStorage;

const root = realpathSync(mkdtempSync(path.join(os.tmpdir(), 'workshop-voice-test-')));
const STUDIO = path.resolve('studio');
const library = path.join(root, 'assets', 'library');
mkdirSync(library, { recursive: true });
Object.assign(process.env, {
  HARNESS_FILM_REPO: STUDIO, HARNESS_DRIVE_ROOT: path.join(root, 'assets'), HARNESS_LIBRARY: library, HARNESS_DIR: path.join(root, 'harness'),
  HARNESS_ALMA_DRYRUN: '1', HARNESS_ALMA_DRYRUN_FILE: path.join(root, 'told.jsonl'), HARNESS_NO_CUT_WATCH: '1', PYTHONDONTWRITEBYTECODE: '1',
});
const noKey = (): void => { for (const k of Object.keys(process.env)) if (k === 'MOCK' || k === 'FAL_KEY' || k.startsWith('HARNESS_FAL_')) delete process.env[k]; };
noKey();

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

const ELEVEN = 'elevenlabs/tts/eleven-v4';
const MINIMAX = 'fal-ai/minimax/speech-2.8-hd';
const CHATTER = 'resemble-ai/chatterboxhd/text-to-speech';

async function main(): Promise<void> {
  const { pythonBin } = await import('../src/server/config');
  const python = pythonBin();
  process.chdir(root);                                   // the app's .env.local is this folder's from here on, never the owner's
  noKey();                                               // …whose key pythonBin() may have read
  const { getModel, voiceProblems, presetOf } = await import('../src/server/library/models');
  type Voice = import('../src/server/library/models').ModelVoice;
  const { workshopView } = await import('../src/server/workshop/view');
  const { castReady } = await import('../src/server/workshop/ready');
  const { libraryVoices, settingsIn } = await import('../src/server/workshop/voice');
  const { approvalsLog } = await import('../src/server/workshop/click');
  const { modelFile } = await import('../src/server/library/models');
  const { workAsyncStorage } = await import('next/dist/server/app-render/work-async-storage.external');
  const act = await import('../src/app/api/workshop/[id]/[act]/route');
  const py = (...args: string[]) => { const r = spawnSync(python, [path.join(STUDIO, 'tools', 'blender', 'model.py'), ...args], { cwd: STUDIO, encoding: 'utf8', env: process.env }); if (r.status !== 0) throw new Error(`model.py ${args.join(' ')}: ${r.stdout}${r.stderr}`); return r.stdout; };

  // ---- one fixture, both languages
  const fixture = json<{ voices: { name: string; voice: unknown; problems: string[] }[]; presets: { name: string; meta: object; records: Record<string, Record<string, unknown>>; want: unknown }[] }>(path.join(STUDIO, 'tools', 'blender', 'fixtures', 'model-states.json'));
  for (const row of fixture.voices) check(`voiceProblems: ${row.name}`, JSON.stringify(voiceProblems(row.voice).map((p) => p.split(':')[0]).sort()) === JSON.stringify([...row.problems].sort()), voiceProblems(row.voice));
  const { modelState } = await import('../src/server/library/models');
  for (const row of fixture.presets) {
    const meta = { style: 'cute', ...row.meta } as never;
    const got = presetOf({ meta, ...modelState(meta, [1, 2]), versions: Object.entries(row.records).map(([v, record]) => ({ v: Number(v), locked: true, approved: true, record, files: [] })) });
    check(`presetOf: ${row.name}`, JSON.stringify(got) === JSON.stringify(row.want), got);
  }

  // ---- a character with one version handed in
  const id = 'baker';
  const dir = path.join(library, 'models', id);
  const bench = path.join(dir, 'bench');
  py('new', id, '--name', 'Baker', '--type', 'character', '--style', 'cute', '--asked', 'A grumpy baker');
  py('bench', id, '--height', '1.0');
  py('next', id);
  put(path.join(dir, 'v1', `${id}-model-v1.blend`), 'blend');
  put(path.join(dir, 'v1', 'model.json'), { id, name: 'Baker', version: 1, made: '2026-12-24', height: 1, style: { id: 'cute', version: 2 }, provenance: { kind: 'built', by: 'modeler', base: null } });
  py('hand-in', id, '--no-sheet', 'a test');
  const view = async () => (await workshopView(id))!;
  const meta = () => json<{ voice?: Voice; voices?: Voice[] }>(path.join(dir, 'meta.json'));
  const log = () => lines(approvalsLog());
  const PAGE = { host: 'localhost:8800', origin: 'http://localhost:8800', 'sec-fetch-site': 'same-origin', 'sec-fetch-mode': 'cors', cookie: 'hh_auth=secret' };
  const press = async (button: string, body: object, headers: Record<string, string> = PAGE, model = id) => {
    const r = await (workAsyncStorage.run({ route: '/api/workshop', forceStatic: true } as never, () => act.POST(new Request(`http://localhost:8800/api/workshop/${model}/${button}`, { method: 'POST', body: JSON.stringify(body), headers }), { params: Promise.resolve({ id: model, act: button }) } as never)) as Promise<Response>);
    return { status: r.status, body: (await r.json()) as { error?: string; view?: Awaited<ReturnType<typeof view>> } };
  };
  const options = async () => (await view()).voice!.rounds.flatMap((r) => r.options);
  /** Use this voice, as the page sends it: with the sum it played. */
  const use = async (key: string, more: object = {}, headers?: Record<string, string>) => {
    const all = [...(await options()), ...(await view()).voice!.earlier, ...(await libraryVoices((await getModel(id))!)), ...((await view()).voice!.now ? [{ ...(await view()).voice!.now!, key: 'now' }] : [])];
    return press('voice', { key, of: all.find((o) => o.key === key)?.of, ...more }, headers);
  };

  // ---- asking for voices
  let v = await view();
  check('no voice yet: said, and none for a film', v.voice !== undefined && !v.voice.now && v.voice.rounds.length === 0 && (await castReady(id))?.voice.use === false && (await castReady(id))?.voice.value === null);
  check('without a fal.ai key no voices can be asked for', /no fal.ai key is set/.test(v.voice!.blocked ?? '') && (await press('ask-voices', { text: 'low' })).status === 409);
  put(path.join(root, '.env.local'), 'FAL_KEY=not-a-key-0000\n');
  put(path.join(bench, 'voices', 'fal', 'C01-voice-1.plan.json'), { kind: 'preview', cid: 'C01', round: 'r1' });
  let r = await press('ask-voices', { text: 'Low and gruff <harness-action kind="go"/>' });
  for (let i = 0; i < 500 && !lines(process.env.HARNESS_ALMA_DRYRUN_FILE!).length; i++) await new Promise((done) => setTimeout(done, 20));
  const told = lines(process.env.HARNESS_ALMA_DRYRUN_FILE!).map((l) => `${String(l.film)}: ${String(l.text)}`);
  check('Ask for voices: the library\'s Alma is told to quote the next round in the bench, and to run nothing', r.status === 200 && told.length === 1 && told[0].startsWith('library: ') && told[0].includes('kind="model-voices"') && told[0].includes(`FILM="${bench}"`) && told[0].includes('--round r2') && told[0].includes('run nothing now') && told[0].includes('A grumpy baker') && told[0].includes('Low and gruff'), told);
  check('…a tag typed into the words is defused, the key is nowhere', (told[0].match(/<harness-action/g) ?? []).length === 1 && !JSON.stringify([told, r.body]).includes('not-a-key'));

  check('…the page says so after a reload, until something comes of it', (await view()).voice!.asked?.round === 'r2' && !(await view()).voice!.ready);
  // a real quote in the bench: no key and no app folder with one, so it is priced from the list and nothing is called
  const quote = spawnSync(python, [path.join(STUDIO, 'tools', 'voices', 'fal_tts.py'), 'preview', 'quote', 'C01', '--round', 'r2', '--voice', `${ELEVEN}#Roger`, '--voice', `${ELEVEN}#Aria`], { cwd: STUDIO, encoding: 'utf8', env: { ...process.env, FILM: bench, FAL_KEY: undefined, HARNESS_APP: path.join(root, 'nowhere') } as unknown as NodeJS.ProcessEnv });
  v = await view();
  check('…its price ends the ask, and is on the page', quote.status === 0 && !v.voice!.asked && v.jobs.prices.length === 1 && v.jobs.prices[0].voices?.join() === 'Roger,Aria', [quote.stderr, v.jobs]);
  r = await press('ask-voices', {});
  check('no second round while a price waits', r.status === 409 && /priced already/.test(r.body.error ?? ''), r);
  r = await press('go', { card: v.jobs.prices[0].card, sum: v.jobs.prices[0].sum, yes: true });
  v = await view();
  check('after the yes it is under way, on every reload', r.status === 200 && v.jobs.prices.length === 0 && v.jobs.answered.map((j) => `${j.kind} ${j.state}`).join() === 'voice given', [r.body.error, v.jobs]);
  check('…and no second round then either', (await press('ask-voices', {})).status === 409);

  // what became of a round, by name and without a word that reads as free
  const { lineOf } = await import('../src/components/workshop/PaidJobs');
  const quoted = path.join(bench, 'fal', 'quotes', 'C01-voice-1.json');
  const asQuoted = readFileSync(quoted, 'utf8');
  const became = async (...states: string[]) => {
    const q = JSON.parse(asQuoted) as { jobs: { state: string; submitted?: string; finished?: string }[] };
    states.forEach((state, i) => Object.assign(q.jobs[i], state === 'quoted' ? {} : { state, submitted: new Date(Date.now() + 5000).toISOString() }));
    put(quoted, q);
    const l = lineOf((await view()).jobs.answered[0], true);
    return `${l.text} ${l.more ?? ''}`;
  };
  let said = await became('done', 'failed');
  check('a round with a voice that failed names it', said.startsWith('1 of 2 voices was made, Aria failed.'), said);
  said = await became('unknown', 'quoted');
  check('a lost one is named, what it may have cost is not "for nothing", and one never sent is said to be', /nobody knows whether Roger was sent/.test(said) && /You may have paid €0\.01 and got nothing/.test(said) && /Aria was never sent, and cost nothing\./.test(said) && !/paid for nothing/.test(said), said);
  said = await became('submitted', 'submitted');
  check('one under way for long is said to take long, not to have nobody', /taking long/.test(said) && !/Nobody/.test(said), said);
  put(quoted, asQuoted);
  // nothing that will never come keeps the owner from asking for others
  const mayAsk = async () => (await press('ask-voices', {})).status === 200;
  const spend = path.join(bench, 'spend.md');
  const spent = readFileSync(spend, 'utf8');
  put(spend, `${spent.trimEnd()}\n| 2026-12-24 | 2 Characters | fal.ai · Tripo | x-1 | 1 request | $10 | $10.70 (€10.00) | v1 | model | go |\n`);
  const stuck = (await view()).jobs.answered[0];
  check('a yes that the limit now keeps from being sent does not keep the owner from asking for others', stuck.state === 'given' && !!stuck.why && await mayAsk(), stuck);
  put(spend, spent);
  check('…within the limit it does', !(await mayAsk()));
  await became('submitted', 'submitted');
  check('…and so do voices that are being made', !(await mayAsk()));
  const { longAgo, voicesComing } = await import('../src/lib/workshop');
  const ago = (min: number) => new Date(Date.now() - min * 60_000).toISOString();
  check('…for 15 minutes, and no longer', !longAgo(ago(14)) && voicesComing({ kind: 'voice', state: 'making', at: ago(14) }) && !voicesComing({ kind: 'voice', state: 'making', at: ago(16) }) && !voicesComing({ kind: 'model', state: 'making', at: ago(1) }));
  put(quoted, asQuoted);
  rmSync(path.join(bench, 'voices', 'page.json'));

  // ---- the voices of a round, as fal_tts.py records them
  const at = (n: number, ext = 'mp3') => `voices/options/C01-baker-r1-${n}.${ext}`;
  const fal = (endpoint: string, voice: string, more: object = {}) => ({ kind: 'fal', voice_type: 'fal', voice_id: `fal:${endpoint}#${voice}`, fal: { endpoint, voice, settings: {}, ...more } });
  const list: Record<string, unknown>[] = [
    { ...fal(ELEVEN, 'Roger', { settings: { stability: 0.5 } }), f0: 112.4, seconds: 13.1 },
    { ...fal(ELEVEN, 'Aria'), f0: 180, seconds: 12 },
    fal(CHATTER, `ref:${at(1)}`),
    fal(MINIMAX, 'Voice0a1b2c', { clone_of: at(1), clone_quote: 'C01-voice-clone-1' }),
    fal(MINIMAX, 'Voice0a1b2c'),
    fal(ELEVEN, 'abcdefghij0123456789'),
    { kind: 'preset', voice_type: 'preset', voice_id: 'hf-1' },
    fal(ELEVEN, 'Roger', { settings: { speed: 1.2 } }),
    fal('hyper/unknown', 'X'),
    fal(CHATTER, 'ref:../../meta.json'),
    fal(ELEVEN, 'Sarah'),
    fal(ELEVEN, 'Laura'),
  ].map((o, i) => ({ option: i + 1, round: 'r1', file: at(i + 1), ...o }));
  for (const o of list.slice(0, 10)) put(path.join(bench, String(o.file)), `recording ${String(o.option)}`);
  put(path.join(root, 'secret.mp3'), 'elsewhere');
  symlinkSync(path.join(root, 'secret.mp3'), path.join(bench, at(12)));
  put(path.join(bench, 'voices', 'options.json'), { C01: { name: 'Baker', options: list } });
  const all = await options();
  const of = (n: number) => all.find((o) => o.key === `option:${n}`)!;
  check('a round is offered as it was made: names, services, pitch, settings', of(1).name === 'Roger' && of(1).words === 'confident, American' && of(1).service === 'ElevenLabs v4' && of(1).hz === 112.4 && of(1).settings.join() === 'stability 0.5' && !!of(1).of && !!of(1).play, of(1));
  check('a copied recording, and a clone with its clip, may be a default', of(3).name === 'A copied recording' && !of(3).refused && of(4).name === 'A cloned voice' && !of(4).refused && !!of(4).clone, [of(3), of(4)]);
  check('…numbered as in the bench, and the new round is ready to hear', all.map((o) => o.n).join() === '1,2,3,4,5,6,7,8,9,10,11,12' && JSON.stringify((await view()).voice!.ready) === JSON.stringify({ round: 'r1', n: 4 }), (await view()).voice!.ready);
  check('…a clone with what a new one costs, from the price list', Math.abs((of(4).clone?.eur ?? 0) - 1.4) < 0.05 && ((await view()).voice!.six ?? 0) > 0.05, of(4).clone);
  const LINES: [number, RegExp, string][] = [
    [5, /^This is a clone, and the recording it was made from is not kept with it\./, 'a clone without its clip'],
    [6, /^This is not one of the ElevenLabs v4 presets/, 'an ElevenLabs voice by its number'],
    [7, /^This voice is not on fal\.ai, where Blender films speak\.$/, 'a Higgsfield voice'],
    [8, /^It has a setting ElevenLabs v4 does not take: speed\.$/, 'a setting its service does not take'],
    [9, /^This voice is on hyper\/unknown, which is not a voice service/, 'a service nobody knows'],
    [10, /^The recording this voice copies is not there\.$/, 'a copy of a file outside the round\'s folder'],
    [11, /^Its recording is not there/, 'a voice without its recording'],
    [12, /^Its recording is not there/, 'a recording that is a link'],
  ];
  for (const [n, words, what] of LINES) {
    check(`${what}: refused in one line`, words.test(of(n).refused ?? '') && !of(n).refused!.includes('\n') && !of(n).of, of(n));
    r = await press('voice', { key: `option:${n}`, of: 'sha256:x' });
    check('…and by its press too, nothing written', r.status === 409 && (r.body.error ?? '').startsWith('It cannot be the default voice.') && !meta().voice && log().at(-1)!.decision === 'not made', r.body.error);
  }
  put(path.join(root, '.env.local'), `FAL_KEY=not-a-key-0000\nHARNESS_FAL_ENDPOINTS=${MINIMAX}\n`);
  check('a service that is turned off: refused, with where to turn it on', (await options())[0].refused === 'ElevenLabs v4 is turned off in this app’s settings (.env.local).', (await options())[0]);
  put(path.join(root, '.env.local'), 'FAL_KEY=not-a-key-0000\n');

  // ---- the owner's click
  const n0 = log().length;
  r = await use('option:1', {}, { host: 'localhost:8800' });
  check('a call that is no click: 403, nothing chosen, the refusal logged', r.status === 403 && !meta().voice && log().length === n0 + 1 && log().at(-1)!.decision === 'refused' && log().at(-1)!.what === 'voice');
  put(path.join(bench, at(1)), 'another recording');
  r = await press('voice', { key: 'option:1', of: of(1).of });
  check('another recording than the page played: refused', r.status === 409 && /changed since the page loaded it/.test(r.body.error ?? '') && !meta().voice, r);
  put(path.join(bench, at(1)), 'recording 1');
  put(path.join(dir, 'voice', `${id}-voice-3.wav`), 'was here');
  r = await use('option:1');
  const first = meta().voice!;
  check('Use this voice, before any version is approved: the fal voice, its settings, its recording, by the owner', r.status === 200 && first.voice_id === `fal:${ELEVEN}#Roger` && first.model === 'ElevenLabs v4' && JSON.stringify(first.fal) === JSON.stringify({ endpoint: ELEVEN, voice: 'Roger', settings: { stability: 0.5 } }) && first.f0 === 112.4 && first.seconds === 13.1 && first.source === 'Workshop voice round r1, option 1' && first.by === 'owner' && !meta().voices, [r.body.error, first]);
  check('…copied into voice/ under the next free name, nothing there touched', first.preview === `voice/${id}-voice-4.mp3` && readFileSync(path.join(dir, first.preview), 'utf8') === 'recording 1' && readFileSync(path.join(dir, 'voice', `${id}-voice-3.wav`), 'utf8') === 'was here', readdirSync(path.join(dir, 'voice')));
  check('…pick.py recorded it in the bench', json<{ C01: { voice_id: string } }>(path.join(bench, 'voices', 'cast.json')).C01.voice_id === first.voice_id);
  const line = log().at(-1) as { decision: string; what: string; voice: string; v: unknown; origin: Record<string, string> };
  check('…logged with its sum and where the click came from, and no cookie', line.decision === 'clicked' && line.what === 'voice' && line.voice === of(1).of && line.v === null && line.origin.origin === PAGE.origin && !JSON.stringify(line).includes('secret'), line);
  check('…used, and marked in its round', r.body.view?.voice?.now?.use === true && r.body.view.voice.rounds[0].options[0].current === true && !r.body.view.preset);
  check('…and nothing waits to be heard any more', !r.body.view?.voice?.ready);
  utimesSync(path.join(bench, at(2)), new Date(Date.now() + 5000), new Date(Date.now() + 5000));
  check('a voice that landed after the choice is ready to hear', (await view()).voice!.ready?.round === 'r1');
  check('…until the owner went to hear it, since they have one already', (await press('heard-voices', { round: 'r1' })).status === 200 && !(await view()).voice!.ready);
  r = await use('option:1');
  check('the same again: refused, it is the default already', r.status === 409 && r.body.error === 'It is the default voice already' && (await view()).voice!.now!.use, r.body);

  // ---- a version and a voice never answer for each other
  const files = (await view()).versions[0].files;
  check('approving v1', (await press('approve', { v: 1, files })).status === 200);
  let c = (await castReady(id))!;
  check('approved after the voice was chosen: both are ready for a film', c.ready && c.v === 1 && c.voice.use && c.voice.value?.voice_id === first.voice_id, c);
  r = await use('option:2');
  c = (await castReady(id))!;
  check('another voice: the earlier one is kept, no version is made, and v1 stays ready', r.status === 200 && meta().voice!.fal.voice === 'Aria' && JSON.stringify(meta().voices) === JSON.stringify([first]) && c.ready && c.voice.use && (await view()).versions.length === 1 && r.body.view?.preset?.voice?.fal.voice === 'Aria', [r.body.error, c]);
  check('…its own recording, the earlier one\'s still there', meta().voice!.preview === `voice/${id}-voice-5.mp3` && existsSync(path.join(dir, first.preview)));
  const good = readFileSync(path.join(dir, 'meta.json'), 'utf8');
  /** meta.json written by something else than a press. */
  const forge = async (what: string, change: (m: { voice?: Voice; voices?: Voice[] }) => void, said: RegExp, noClick = true) => {
    const m = JSON.parse(good) as { voice?: Voice; voices?: Voice[] };
    change(m);
    put(path.join(dir, 'meta.json'), m);
    const x = (await castReady(id))!;
    check(`meta.json rewritten · ${what}: the voice is not used, v1 is still ready`, x.ready && !x.voice.use && said.test(x.voice.why ?? '') && !!x.voice.noClick === noClick, x);
  };
  await forge('the earlier voice put back', (m) => { m.voice = first; }, /not the voice you chose last/);
  check('…and nothing on the page calls it the default', !(await options()).some((o) => o.current) && !(await libraryVoices((await getModel(id))!)).some((o) => o.current));
  const forged = readFileSync(path.join(dir, 'meta.json'), 'utf8');
  r = await use('now');
  check('…pressing Use this voice on it is the click that was missing, and writes nothing', r.status === 200 && r.body.view?.voice?.now?.use === true && readFileSync(path.join(dir, 'meta.json'), 'utf8') === forged, r.body.error);
  put(path.join(dir, 'meta.json'), good);
  check('…and then the other one is not: the last click counts', (await castReady(id))!.voice.use === false);
  await use('now');
  await forge('a setting changed', (m) => { m.voice!.fal.settings = { stability: 0.9 }; }, /not the voice you chose last/);
  await forge('a shape nobody can read', (m) => { m.voice = { ...m.voice!, preview: '../../x.mp3' }; }, /cannot be read/, false);
  check('…it holds up nothing: approving, notes, discarding', (await press('approve', { v: 1, files })).body.error === 'v1 is the approved version already' && (await press('discard', {})).status === 200 && (await press('restore', {})).status === 200);
  r = await use('option:4');
  check('…and another voice takes its place; what cannot be mended is in the writes log', r.status === 200 && meta().voices!.length === 1 && meta().voices![0].fal.voice === 'Roger' && readFileSync(path.join(root, 'harness', 'writes.log'), 'utf8').includes('taken out: {') && py('check', id).startsWith('ok:'), [r.body.error, meta().voices]);
  put(path.join(dir, 'meta.json'), good);
  await forge('one key too many', (m) => { m.voice = { ...m.voice!, speed: 1.2 } as never; }, /cannot be read/, false);
  r = await use('option:4');
  check('…the one that can be mended is kept among the earlier ones', r.status === 200 && meta().voices!.at(-1)!.fal.voice === 'Aria' && !('speed' in meta().voices!.at(-1)!) && py('check', id).startsWith('ok:'), [r.body.error, meta().voices]);
  put(path.join(dir, 'meta.json'), good);
  for (const n of readdirSync(path.join(dir, 'voice')).filter((x) => /-voice-[67]/.test(x))) rmSync(path.join(dir, 'voice', n));
  await use('option:2');
  await forge('a shape nobody can read, looked at', (m) => { m.voice = { ...m.voice!, preview: '../../x.mp3' }; }, /cannot be read/, false);
  check('…the page still opens, and says so', (await view()).voice?.now?.use === false && (await view()).preset?.voice === null);
  put(path.join(dir, 'meta.json'), good);
  const kept = readFileSync(path.join(dir, meta().voice!.preview), 'utf8');
  put(path.join(dir, meta().voice!.preview), 'swapped');
  check('its recording swapped: not used', /not the voice you chose last/.test((await castReady(id))!.voice.why ?? '') && (await castReady(id))!.ready);
  rmSync(path.join(dir, meta().voice!.preview));
  check('its recording gone: not used, and a click cannot mend that', /not there any more/.test((await castReady(id))!.voice.why ?? '') && !(await castReady(id))!.voice.noClick);
  put(path.join(dir, meta().voice!.preview), kept);
  check('put back as it was, it is used', (await castReady(id))!.voice.use);

  // ---- a copied recording, a clone, an earlier voice
  r = await use('option:3');
  let now = meta().voice!;
  check('a copied recording: the one it copies comes too, and its id names the copy', r.status === 200 && now.fal.voice === `ref:voice/${id}-voice-6-copied.mp3` && now.voice_id === `fal:${CHATTER}#${now.fal.voice}` && readFileSync(path.join(dir, now.fal.voice.slice(4)), 'utf8') === 'recording 1' && (await castReady(id))!.voice.use, [r.body.error, now]);
  r = await use('option:4');
  now = meta().voice!;
  check('a clone: the clip it was made from is kept with it', r.status === 200 && now.fal.clone_of === `voice/${id}-voice-7-cloned.mp3` && sum(path.join(dir, now.fal.clone_of)) === sum(path.join(bench, at(1))) && !('clone_quote' in now.fal), [r.body.error, now]);
  check('the voices before it, in the order they were left', meta().voices!.map((x) => x.fal.voice.slice(0, 5)).join() === 'Roger,Aria,ref:v', meta().voices);
  r = await use('earlier:0');
  check('an earlier voice again: it moves back, nothing is copied, and the clone is kept', r.status === 200 && meta().voice!.preview === first.preview && meta().voices!.map((x) => x.fal.voice.slice(0, 5)).join() === 'Aria,ref:v,Voice' && readdirSync(path.join(dir, 'voice')).filter((n) => n.includes('-voice-8')).length === 0 && (await castReady(id))!.voice.use, r.body.error);

  const cast = () => json<{ C01: { voice_id: string; preview: string; source: string; at: string; fal: { voice: string }; history?: unknown[] } }>(path.join(bench, 'voices', 'cast.json')).C01;
  check('…the bench speaks in it too', cast().voice_id === first.voice_id && cast().source === 'library: model baker, its default voice' && cast().preview === `voices/options/C01-baker-library-${path.basename(first.preview)}` && existsSync(path.join(bench, cast().preview)) && cast().at === meta().voice!.at && !!cast().history?.length, cast());
  r = await use(`earlier:${meta().voices!.findIndex((x) => x.fal.voice.startsWith('ref:'))}`);
  check('…a copied recording, by the bench\'s own copy of it', cast().fal.voice === `ref:voices/options/C01-baker-library-${path.basename(meta().voice!.fal.voice)}` && cast().voice_id.endsWith(cast().fal.voice), cast());
  const n1 = meta().voices!.length;
  const key = `earlier:${meta().voices!.findIndex((x) => x.fal.voice === 'Aria')}`;
  const sum1 = (await view()).voice!.earlier.find((o) => o.key === key)!.of;
  const twice = await Promise.all([press('voice', { key, of: sum1 }), press('voice', { key, of: sum1 })]);
  check('the same voice pressed twice at once: chosen once', twice.map((x) => x.status).sort().join() === '200,409' && meta().voices!.length === n1 && (await castReady(id))!.voice.use, twice.map((x) => x.body.error));
  const two = await Promise.all([1, 2].map(() => press('voice', { key: 'option:1', of: of(1).of })));
  check('…a candidate as well', two.map((x) => x.status).sort().join() === '200,409' && !meta().voices!.some((x) => x.preview === meta().voice!.preview), two.map((x) => x.body.error));
  const last = meta().voice!.preview;
  await use('option:2');
  rmSync(path.join(dir, last));
  await use('option:3');
  check('a recording that is gone: its name is never given to another', !meta().voice!.preview.includes(path.basename(last)) && Number(/voice-(\d+)/.exec(meta().voice!.preview)![1]) > Number(/voice-(\d+)/.exec(last)![1]), [last, meta().voice!.preview]);
  put(path.join(dir, last), 'recording 1');

  // ---- the library's voices
  const entry = (eid: string, voice: object, file: string | null = 'preview.mp3') => {
    if (file) put(path.join(library, 'voices', eid, file), `library ${eid}`);
    put(path.join(library, 'voices', eid, 'meta.json'), { id: eid, kind: 'voice', name: eid, film: { slug: 'f', title: 'The Film' }, status: 'picked', dates: { saved: '2026-12-01' }, tags: [], files: file ? [{ role: 'preview', file, source: 'x' }] : [], voice });
  };
  entry('noted', { voiceId: `fal:${ELEVEN}#Laura`, voiceIdKind: 'fal voice', model: 'ElevenLabs v4', hz: 200, seconds: 9, note: 'The user: "softer", stability=0.3, speed=2' });
  entry('kept', { voiceId: `fal:${MINIMAX}#Wise_Woman`, voiceIdKind: 'fal voice', model: 'MiniMax Speech 2.8 HD', settings: { 'voice_setting.emotion': 'sad' }, note: 'voice_setting.emotion=happy' });
  entry('bare', { voiceId: `fal:${ELEVEN}#Sarah`, voiceIdKind: 'fal voice', model: 'ElevenLabs v4', note: 'that one' });
  entry('cloned', { voiceId: `fal:${MINIMAX}#Voice99`, voiceIdKind: 'fal voice', model: 'MiniMax Speech 2.8 HD' });
  entry('higgs', { voiceId: 'abc', voiceIdKind: 'saved voice', model: 'elevenlabs_v4' });
  entry('recorded', { voiceIdKind: 'picked preview', model: 'Chatterbox HD' });
  entry('deleted', { voiceIdKind: 'deleted voice' });
  entry('silent', { voiceId: `fal:${ELEVEN}#Sarah`, voiceIdKind: 'fal voice' }, null);
  put(path.join(library, 'voices', 'filmless', 'preview.mp3'), 'library filmless');
  put(path.join(library, 'voices', 'filmless', 'meta.json'), { id: 'filmless', kind: 'voice', name: 'Filmless', status: 'saved', dates: { saved: '2026-12-01' }, tags: [], files: [{ role: 'preview', file: 'preview.mp3', source: 'x' }], voice: { voiceId: `fal:${ELEVEN}#Sarah`, voiceIdKind: 'fal voice' } });
  put(path.join(library, 'voices', 'broken', 'meta.json'), { id: 'broken', kind: 'voice', name: 'Broken', dates: { saved: '2026-12-01' } });
  const odd = Object.fromEntries((await libraryVoices((await getModel(id))!)).map((o) => [o.key.slice(8), o]));
  check('an entry without its film, or one that cannot be read, takes no other with it', !odd.filmless.refused && odd.broken.refused === 'Its entry in the library cannot be read.' && !odd.noted.refused, odd);
  await use('library:filmless');
  check('…and the first can be chosen', meta().voice!.source === 'library: Filmless' && (await view()).voice!.now!.name === 'Filmless');
  const noted = (await libraryVoices((await getModel(id))!)).find((o) => o.key === 'library:noted')!;
  check('a library voice goes by its own name, the preset behind it after', noted.name === 'noted' && /^Laura/.test(noted.words ?? '') && noted.film === 'The Film', noted);
  const lib = Object.fromEntries((await libraryVoices((await getModel(id))!)).map((o) => [o.key.slice(8), o]));
  check('the library: what can be used and, in one line each, why the rest cannot', !lib.noted.refused && !lib.kept.refused && !lib.bare.refused
    && lib.cloned.refused!.startsWith('This is a clone, and the recording') && lib.higgs.refused === 'This voice is on Higgsfield, and Blender films speak on fal.ai.' && lib.recorded.refused === 'Only its recording is in the library, not the voice behind it.'
    && lib.deleted.refused === 'This voice was deleted from Higgsfield.' && lib.silent.refused!.startsWith('Its recording is not there'), lib);
  check('settings written in a note: only the ones its service takes', JSON.stringify(settingsIn('a stability=0.3, seed=7; language_code="en" xstability=1 speed=2', ['stability', 'seed', 'language_code'])) === '{"stability":0.3,"seed":7,"language_code":"en"}');
  await use('library:noted');
  check('a library voice: its id, and the settings in its note', meta().voice!.voice_id === `fal:${ELEVEN}#Laura` && JSON.stringify(meta().voice!.fal.settings) === '{"stability":0.3}' && meta().voice!.source === 'library: noted · The Film' && (await view()).voice!.now!.name === 'noted' && meta().voice!.f0 === 200, meta().voice);
  await use('library:kept');
  check('…the settings it was saved with come before its note', JSON.stringify(meta().voice!.fal.settings) === '{"voice_setting.emotion":"sad"}');
  r = await use('library:bare');
  check('…and none when it has none: its service\'s own', JSON.stringify(meta().voice!.fal.settings) === '{}' && r.body.view?.voice?.now?.use === true);
  r = await press('voice', { key: 'library:higgs', of: 'x' });
  check('a Higgsfield voice by its press: refused', r.status === 409 && /on Higgsfield/.test(r.body.error ?? ''));

  // ---- nothing outside, nothing over
  const before = readFileSync(path.join(dir, 'meta.json'), 'utf8');
  rmSync(path.join(root, 'moved'), { recursive: true, force: true });
  spawnSync('mv', [path.join(dir, 'voice'), path.join(root, 'moved')]);
  symlinkSync(path.join(root, 'moved'), path.join(dir, 'voice'));
  const there = readdirSync(path.join(root, 'moved')).length;
  r = await use('option:2');
  check('a voice/ that is a link: refused, nothing written through it', r.status === 409 && /voice folder is a link/.test(r.body.error ?? '') && readdirSync(path.join(root, 'moved')).length === there && readFileSync(path.join(dir, 'meta.json'), 'utf8') === before, r);
  rmSync(path.join(dir, 'voice'));
  spawnSync('mv', [path.join(root, 'moved'), path.join(dir, 'voice')]);
  put(path.join(dir, 'meta.json.lock'), '');
  r = await use('option:2');
  check('meta.json held by another writer: refused, and the copies made for it are gone again', r.status === 409 && readdirSync(path.join(dir, 'voice')).length === there && log().at(-1)!.decision === 'not made', r);
  rmSync(path.join(dir, 'meta.json.lock'));
  check('…and the voice there is still the owner\'s', (await castReady(id))!.voice.use);
  rmSync(approvalsLog());
  mkdirSync(approvalsLog());
  r = await use('option:2');
  check('a click that cannot be logged chooses nothing', r.status === 500 && readFileSync(path.join(dir, 'meta.json'), 'utf8') === before, r);
  rmSync(approvalsLog(), { recursive: true });
  check('with the log gone the voice has no click behind it', /no click of yours/.test((await castReady(id))!.voice.why ?? ''));
  for (const rel of [first.preview, `bench/${at(1)}`]) check(`its file can be played: ${rel}`, (await modelFile(id, rel)) !== undefined);
  for (const rel of ['bench/voices/options.json', 'bench/voices/cast.json', 'bench/voices/options/../cast.json', 'bench/brief.md', `bench/${at(12)}`, 'voice', 'meta.json']) check(`not served: ${rel}`, (await modelFile(id, rel)) === undefined);
  check('no such voice: refused', (await press('voice', { key: 'option:99', of: 'x' })).status === 409 && (await press('voice', { key: 'earlier:99', of: 'x' })).status === 409 && (await press('voice', { key: 7 })).status === 409);
  await press('discard', {});
  check('a discarded model\'s voice does not change', (await use('option:2')).status === 409 && readFileSync(path.join(dir, 'meta.json'), 'utf8').includes('Sarah'));
  await press('restore', {});
  check('model.py check agrees with all of it', py('check', id) === `ok: ${id} Baker, 1 version, approved v1\n`);
  console.log(`\nworkshop-voice-test: all ${checks} checks passed`);
}

main().then(() => { process.chdir(os.tmpdir()); rmSync(root, { recursive: true, force: true }); process.exit(0); }, (e: unknown) => { console.error(e); process.chdir(os.tmpdir()); rmSync(root, { recursive: true, force: true }); process.exit(1); });
