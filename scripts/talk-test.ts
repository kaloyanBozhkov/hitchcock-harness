// npx tsx scripts/talk-test.ts
// A talk's recordings on their way from the phone (#246, src/server/talks/, /api/talks), through the routes as the page calls them, on
// talks in a temp folder: whatever order, repeats, gaps, lost answers and halves they come in, a recording is byte for byte what was
// recorded, also when the talk is looked at meanwhile; the app stopped at any step loses nothing and doubles nothing; what stops coming is closed with what came, up to its last
// whole block, and goes on if the page has more; one recorded again takes the old one's place, unless a call cut it short. What is no
// sound recording is refused by ffprobe and set aside. A full disk in the middle of any small file, sound without its .json, and links in the
// folder that lead out of it. Limits, bad ids, other files, no room, two at once, an older page, and no press.
// Then what the Mac writes down of it (#248), by the studio's own talk.py with only Whisper stood in: one at a time, the app started again in
// the middle, a run that dies or never ends, Try again, another language, and nothing said in any log. (test_talk.py has the tool alone.)
// Needs ffmpeg, ffprobe and the studio's Python. The temp folder is deleted after.
import { AsyncLocalStorage } from 'node:async_hooks';
import { createHash } from 'node:crypto';
import { execFileSync, spawn } from 'node:child_process';
import { appendFileSync, copyFileSync, existsSync, mkdirSync, mkdtempSync, promises as fsp, readdirSync, readFileSync, realpathSync, renameSync, rmSync, statSync, symlinkSync, truncateSync, utimesSync, writeFileSync } from 'node:fs';
import { syncBuiltinESMExports } from 'node:module';
import os from 'node:os';
import path from 'node:path';
import type { TalkError, TalkList, TalkView } from '../src/lib/talk';

// Next's server sets this before any of its modules load; the routes below run in a stand-in request scope
(globalThis as { AsyncLocalStorage?: unknown }).AsyncLocalStorage = AsyncLocalStorage;

const root = realpathSync(mkdtempSync(path.join(os.tmpdir(), 'talk-test-')));
// the studio's own Python: this test's studio is a temp folder without one, and the machine's python3 need not have numpy
const PYTHON = path.resolve('studio/.venv/bin/python');
if (!process.env.HARNESS_PYTHON && existsSync(PYTHON)) process.env.HARNESS_PYTHON = PYTHON;
const talks = path.join(root, 'assets', 'talks');
mkdirSync(path.join(root, 'assets'));
Object.assign(process.env, { HARNESS_FILM_REPO: root, HARNESS_DRIVE_ROOT: path.join(root, 'assets'), HARNESS_LIBRARY: path.join(root, 'assets', 'library'), HARNESS_DIR: path.join(root, 'harness'), HARNESS_ALMA_DRYRUN: '1', HARNESS_FFPROBE: path.join(root, 'ffprobe') });
delete process.env.MOCK;

let checks = 0;
function check(what: string, ok: boolean, got?: unknown): void {
  checks++;
  if (!ok) { console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got).slice(0, 900)}`}`); throw new Error(`failed: ${what}`); }
  console.log(`ok · ${what}`);
}
const sha = (b: Uint8Array): string => createHash('sha256').update(b).digest('hex');
/** Every file under a folder with its sum. */
const all = (dir: string): Record<string, string> => Object.fromEntries((readdirSync(dir, { recursive: true, withFileTypes: true })).filter((e) => e.isFile()).map((e) => { const f = path.join(e.parentPath, e.name); return [path.relative(dir, f), sha(readFileSync(f))]; }));

async function main(): Promise<void> {
  const { ffmpegBin, pythonBin, onPath } = await import('../src/server/config');
  // while `hangs` is there, ffprobe never ends and does not care about being told to; it says in `asked` that it was
  writeFileSync(path.join(root, 'ffprobe'), `#!/bin/sh\ncd '${root}'\nif [ -e hangs ]; then echo x >> asked; trap '' TERM; while :; do sleep 0.2; done; fi\nexec '${onPath('ffprobe')}' "$@"\n`, { mode: 0o755 });
  const { workAsyncStorage } = await import('next/dist/server/app-render/work-async-storage.external');
  const list = await import('../src/app/api/talks/route');
  const one = await import('../src/app/api/talks/[slug]/route');
  const act = await import('../src/app/api/talks/[slug]/[act]/route');
  const sound = await import('../src/app/api/talks/[slug]/sound/[id]/route');
  const { lookAfterTalks, LIMITS } = await import('../src/server/talks/pieces');
  const { PIECE_BYTES } = await import('../src/lib/talk');

  // ---- the page, stood in
  const HOST = 'https://my-mac.example';
  const PAGE = { host: 'my-mac.example', origin: HOST, 'sec-fetch-site': 'same-origin', 'sec-fetch-mode': 'cors' };
  type Got<T> = { status: number; body: T & TalkError };
  const scoped = <T>(fn: () => T): T => workAsyncStorage.run({ route: '/api/talks', forceStatic: true } as never, fn) as T;
  const got = async <T>(r: Promise<Response>): Promise<Got<T>> => { const x = await r; return { status: x.status, body: (await x.json()) as T & TalkError }; };
  const post = <T = TalkView>(slug: string, what: string, body: object, headers: Record<string, string> = PAGE) =>
    got<T>(scoped(() => act.POST(new Request(`${HOST}/api/talks/${slug}/${what}`, { method: 'POST', body: JSON.stringify(body), headers }), { params: Promise.resolve({ slug, act: what }) } as never)));
  const piece = (slug: string, take: string, offset: number | string, bytes: Uint8Array, headers: Record<string, string> = PAGE) =>
    got<{ have: number }>(scoped(() => act.POST(new Request(`${HOST}/api/talks/${slug}/piece`, { method: 'POST', body: bytes as never, headers: { ...headers, 'x-take': take, 'x-offset': String(offset) } }), { params: Promise.resolve({ slug, act: 'piece' }) } as never)));
  const look = async (slug: string): Promise<TalkView> => (await got<TalkView>(scoped(() => one.GET(new Request(HOST), { params: Promise.resolve({ slug }) } as never)))).body;
  const play = (slug: string, id: string, headers: Record<string, string> = {}) => scoped(() => sound.GET(new Request(`${HOST}/api/talks/${slug}/sound/${id}`, { headers }), { params: Promise.resolve({ slug, id }) } as never));
  const make = async (body: object = {}, headers: Record<string, string> = PAGE) => got<TalkView>(scoped(() => list.POST(new Request(`${HOST}/api/talks`, { method: 'POST', body: JSON.stringify(body), headers }))));
  const start = (slug: string, take: string, more: object = {}) => post<{ have: number }>(slug, 'begin', { take, ext: 'm4a', language: 'en', ...more });
  const dir = (slug: string, ...rel: string[]) => path.join(talks, slug, ...rel);
  /** A whole recording as the page sends it. */
  const record = async (slug: string, take: string, file: Buffer, { how = 'stop', step = 20_000, ...more }: { how?: string; step?: number; ext?: string; language?: string; part?: string; file?: boolean } = {}) => {
    await start(slug, take, more);
    for (let at = 0; at < file.length; at += step) await piece(slug, take, at, file.subarray(at, at + step));
    return post(slug, 'end', { take, bytes: file.length, how });
  };
  /** As if the last piece had come 11 minutes ago. */
  const quiet = (slug: string, take: string, ext = 'm4a') => { const f = dir(slug, '.incoming', `${take}.json`); const b = JSON.parse(readFileSync(f, 'utf8')) as object; const then = new Date(Date.now() - 11 * 60_000); writeFileSync(f, JSON.stringify({ ...b, at: then.toISOString() })); const sound_ = dir(slug, '.incoming', `${take}.${ext}`); if (existsSync(sound_)) utimesSync(sound_, then, then); };

  // as Safari makes it: a header, then blocks of a moof and an mdat (here of 2 s)
  const made = (name: string, ...args: string[]): Buffer => { const f = path.join(root, name); execFileSync(ffmpegBin(), ['-y', '-v', 'error', '-f', 'lavfi', ...args, f]); return readFileSync(f); };
  const blocks = (name: string, s: number, hz = 300) => made(name, '-i', `sine=${hz}:d=${s}`, '-c:a', 'aac', '-b:a', '64k', '-movflags', '+empty_moov+default_base_moof', '-frag_duration', '2000000');
  const ten = blocks('ten.m4a', 10);
  const six = blocks('six.m4a', 6, 500);
  const webm = made('a.webm', '-i', 'sine=300:d=5', '-c:a', 'libopus', '-live', '1');

  // ---- a talk
  let l = await got<TalkList>(scoped(() => list.GET()));
  check('no talk yet: an empty list, and room', l.status === 200 && l.body.talks.length === 0 && l.body.room === true, l);
  let a = await make({ title: 'Where lil jimmy jim-jam comes from', language: 'en' });
  const first = a.body.slug;
  check('a new one: a folder named after the day, and nothing in it', a.status === 201 && /^\d{4}-\d\d-\d\d-[a-z2-9]{4}$/.test(first) && a.body.title === 'Where lil jimmy jim-jam comes from' && a.body.parts.length === 0 && a.body.rev === 0 && !a.body.done && !a.body.complete && a.body.room, a);
  check('…the same title again: another folder; and the app\'s log has no title', (await make({ title: 'Where lil jimmy jim-jam comes from' })).body.slug !== first && !/jimmy/i.test(readFileSync(path.join(root, 'harness/writes.log'), 'utf8')));
  a = await make();
  check('…no title: the day', /^Talk of \d+ \w+ \d{4}$/.test(a.body.title), a);
  check('…refused: too long, no such language, no JSON, not from the page', (await make({ title: 'x'.repeat(121) })).status === 400 && (await make({ language: 'xx' })).status === 400 && (await make([])).status === 400 && (await make({}, { host: PAGE.host })).status === 403);
  mkdirSync(dir('spoon'), { recursive: true });
  writeFileSync(dir('spoon', 'talk.json'), JSON.stringify({ version: 1, title: 'The spoon', ask: ['Where did it go?', 'Who had it last?'], language: 'bg', made: '2026-12-01T10:00:00.000Z' }));
  let v = await look('spoon');
  check('one the studio made: its prompts and its language', v.title === 'The spoon' && v.prompts.length === 2 && v.language === 'bg', v);
  for (const slug of ['nobody', '..', '../films', 'Spoon', '', 'a'.repeat(90)]) check(`no such talk: "${slug.slice(0, 12)}"`, (await post(slug, 'begin', { take: 'take-0001', ext: 'm4a', language: 'en' })).status === 404 && 'error' in (await look(slug)));

  // ---- in pieces
  const odd = [0, 1, 700, 701, 20_000, 33_333, ten.length];
  let h = await start('spoon', 'take-0001');
  check('begun: nothing here yet, and on its way as part 1', h.status === 200 && h.body.have === 0 && (await look('spoon')).coming[0].part === 'P01', h);
  for (let i = 1; i < odd.length; i++) h = await piece('spoon', 'take-0001', odd[i - 1], ten.subarray(odd[i - 1], odd[i]));
  check('pieces of any size, a single byte too: all here', h.status === 200 && h.body.have === ten.length, h);
  h = await piece('spoon', 'take-0001', odd[2], ten.subarray(odd[2], odd[4]));
  check('the same piece again changes nothing', h.status === 200 && h.body.have === ten.length, h);
  check('…nor does beginning again', (await start('spoon', 'take-0001')).body.have === ten.length);
  check('no address serves it before it ends', (await play('spoon', 'P01-1')).status === 404);
  let e = await post('spoon', 'end', { take: 'take-0001', bytes: ten.length, how: 'stop' });
  check('ended: part 1, its length, known by the page\'s own id', e.status === 200 && e.body.parts.length === 1 && e.body.parts[0].part === 'P01' && e.body.parts[0].id === 'P01-1' && e.body.parts[0].take === 'take-0001' && Math.abs(e.body.parts[0].seconds - 10) <= 0.1 && e.body.parts[0].state === 'kept' && !e.body.parts[0].cut && e.body.coming.length === 0, e);
  check('…byte for byte what was recorded', sha(readFileSync(dir('spoon', 'recordings/P01-1.m4a'))) === sha(ten) && readdirSync(dir('spoon', '.incoming')).length === 0);
  check('…its end again (the answer was lost): the same, and once', (await post('spoon', 'end', { take: 'take-0001', bytes: ten.length, how: 'stop' })).body.parts.length === 1);
  check('…a late piece of it, and its beginning: here already', (await piece('spoon', 'take-0001', 700, ten.subarray(700, 900))).body.have === ten.length && (await start('spoon', 'take-0001')).body.have === ten.length && (await look('spoon')).coming.length === 0);
  const r = await play('spoon', 'P01-1', { range: 'bytes=100-199' });
  check('it plays, in ranges', r.status === 206 && r.headers.get('content-type') === 'audio/mp4' && Buffer.from(await r.arrayBuffer()).equals(ten.subarray(100, 200)));
  for (const id of ['P01-2', '..', '../page.json', 'P01-1.m4a', 'take-0001']) check(`no sound at ${id}`, (await play('spoon', id)).status === 404);

  // ---- a bad connection
  await start('spoon', 'take-0002');
  await piece('spoon', 'take-0002', 0, six.subarray(0, 5000));
  h = await piece('spoon', 'take-0002', 9000, six.subarray(9000, 12_000));
  check('a missing piece: asked for, by how much is here', h.status === 409 && h.body.have === 5000, h);
  h = await piece('spoon', 'take-0002', 3000, six.subarray(3000, 8000));
  check('one that begins in what is here: only the rest of it', h.status === 200 && h.body.have === 8000, h);
  h = await post<{ have: number }>('spoon', 'end', { take: 'take-0002', bytes: six.length, how: 'stop' });
  check('ended too early: what is missing is asked for', h.status === 409 && h.body.have === 8000, h);
  appendFileSync(dir('spoon', '.incoming/take-0002.m4a'), six.subarray(8000, 8500));
  (globalThis as Record<string, unknown>).__hhTalks = undefined;
  h = await start('spoon', 'take-0002');
  check('the app stopped in the middle of a write: the page goes on from there', h.body.have === 8500, h);
  const rest = six.subarray(8500);
  const many = await Promise.all([rest.subarray(0, 4000), rest.subarray(0, 4000), rest.subarray(0, 4000), rest.subarray(0, 4000)].map((b) => piece('spoon', 'take-0002', 8500, b)));
  check('the same piece four times at once: in once', many.every((x) => x.status === 200 && x.body.have === 12_500), many);
  await piece('spoon', 'take-0002', 12_500, six.subarray(12_500));
  const twice = await Promise.all([1, 2, 3].map(() => post('spoon', 'end', { take: 'take-0002', bytes: six.length, how: 'stop' })));
  check('its end three times at once: one part', twice.every((x) => x.status === 200 && x.body.parts.length === 2), twice.map((x) => x.status));
  check('…byte for byte', sha(readFileSync(dir('spoon', 'recordings/P02-1.m4a'))) === sha(six));

  // ---- pieces that stop coming
  const cut = ten.length - 3000;                     // in the last block's sound
  await start('spoon', 'take-0003', { language: 'bg' });
  await piece('spoon', 'take-0003', 0, ten.subarray(0, cut));
  v = await look('spoon');
  check('quiet for a while: still on its way', v.coming.length === 1 && v.coming[0].bytes === cut && v.parts.length === 2, v.coming);
  quiet('spoon', 'take-0003');
  v = await look('spoon');
  check('…for 10 minutes: a part, marked as cut off, up to its last whole block', v.coming.length === 0 && v.parts[2]?.cut === true && v.parts[2].seconds > 7.5 && v.parts[2].seconds < 9 && v.parts[2].language === 'bg', v.parts[2]);
  const kept = ['m4a', 'tail'].map((x) => readFileSync(dir('spoon', `recordings/P03-1.${x}`)));
  check('…and what came after that block stands beside it: nothing is lost', sha(Buffer.concat(kept)) === sha(ten.subarray(0, cut)) && kept[1].length > 0);
  h = await start('spoon', 'take-0003', { language: 'bg' });
  check('more of it after all: it goes on from what is here', h.status === 200 && h.body.have === cut && (await look('spoon')).coming.length === 0, h);
  h = await piece('spoon', 'take-0003', cut + 100, ten.subarray(cut + 100));
  check('…a gap in it is a gap', h.status === 409 && h.body.have === cut, h);
  h = await piece('spoon', 'take-0003', cut - 50, ten.subarray(cut - 50));
  check('…also without beginning once more', h.status === 200 && h.body.have === ten.length, h);
  e = await post('spoon', 'end', { take: 'take-0003', bytes: ten.length, how: 'stop' });
  check('…the same part, whole, and the longer one counts', e.body.parts.length === 3 && e.body.parts[2].id === 'P03-2' && !e.body.parts[2].cut && Math.abs(e.body.parts[2].seconds - 10) <= 0.1 && e.body.parts[2].others === undefined, e.body.parts[2]);
  check('…byte for byte', sha(readFileSync(dir('spoon', 'recordings/P03-2.m4a'))) === sha(ten));
  // a cut in every place of a file: in the header, in a moof, in the sound
  const { soundOf } = await import('../src/server/record/sound');
  const places: Record<string, string> = {};
  for (const [i, at] of [30, 900, Math.round(ten.length * 0.33), ten.indexOf('moof', 40_000) + 60, ten.length - 40].entries()) {
    const take = `cut-${i}-aaaa`;
    await start('spoon-cut', take).catch(() => undefined);
    if (!i) { mkdirSync(dir('spoon-cut')); copyFileSync(dir('spoon', 'talk.json'), dir('spoon-cut', 'talk.json')); await start('spoon-cut', take); }
    await piece('spoon-cut', take, 0, ten.subarray(0, at)); quiet('spoon-cut', take);
    const x = (await look('spoon-cut')).parts.find((p) => p.take === take);
    places[at] = x ? `${x.seconds}` : 'none';
    if (x) await soundOf(dir('spoon-cut', `recordings/${x.id}.m4a`));
  }
  check('cut anywhere: a part whenever there is a whole block, one ffprobe opens', Object.values(places).filter((x) => x === 'none').length === 2 && Object.values(places).slice(2).every((x) => Number(x) >= 1.9), places);
  check('…and what had none is set aside, not thrown away', readdirSync(dir('spoon-cut', '.incoming')).filter((f) => f.endsWith('.refused.m4a')).length === 2, readdirSync(dir('spoon-cut', '.incoming')));
  await start('spoon', 'take-0004', { ext: 'webm' }); await piece('spoon', 'take-0004', 0, webm.subarray(0, Math.round(webm.length * 0.6))); quiet('spoon', 'take-0004', 'webm');
  await lookAfterTalks();
  v = await look('spoon');
  check('with no page open the app closes it itself; Chrome\'s kind, too', v.parts[3]?.cut === true && v.parts[3].seconds > 2 && v.parts[3].seconds < 4 && existsSync(dir('spoon', 'recordings/P04-1.webm')), v.parts[3]);
  await start('spoon', 'take-0005'); quiet('spoon', 'take-0005');
  v = await look('spoon');
  check('begun, and nothing ever came: no part', v.parts.length === 4 && v.coming.length === 0);
  await start('spoon', 'take-0006'); await piece('spoon', 'take-0006', 0, six); quiet('spoon', 'take-0006'); await look('spoon');
  e = await post('spoon', 'end', { take: 'take-0006', bytes: six.length, how: 'stop' });
  check('closed with all of it before its end came: whole after all', e.status === 200 && e.body.parts[4].id === 'P06-1' && !e.body.parts[4].cut && e.body.parts[4].others === undefined, e.body.parts[4]);

  // ---- a last piece after the end, as from a phone that was locked
  mkdirSync(dir('late')); copyFileSync(dir('spoon', 'talk.json'), dir('late', 'talk.json'));
  e = await record('late', 'late-0001', ten.subarray(0, cut), { how: 'cut' });
  const kept1 = readFileSync(dir('late', 'recordings/P01-1.m4a'));
  h = await piece('late', 'late-0001', cut, ten.subarray(cut));
  check('more after its end: it goes on, and does not go in circles', h.status === 200 && h.body.have === ten.length && (await look('late')).coming[0].part === 'P01', h);
  e = await post('late', 'end', { take: 'late-0001', bytes: ten.length, how: 'stop' });
  check('…one part, whole, and what was kept before is as it was', e.body.parts.length === 1 && e.body.parts[0].id === 'P01-2' && !e.body.parts[0].cut && sha(readFileSync(dir('late', 'recordings/P01-2.m4a'))) === sha(ten) && readFileSync(dir('late', 'recordings/P01-1.m4a')).equals(kept1), e.body.parts);
  // taken up again, and stopped at each step on the way
  copyFileSync(dir('late', 'recordings/P01-2.m4a'), dir('late', '.incoming/late-0001.m4a'));
  check('stopped while it was taken up again: there, and once', (await look('late')).parts[0].id === 'P01-2' && (await start('late', 'late-0001')).body.have === ten.length);
  v = await look('late');
  check('…and nothing more came: no second one is made, and none seems to be on its way', v.coming.length === 0 && readdirSync(dir('late', '.incoming')).length === 0 && v.parts[0].id === 'P01-2' && readdirSync(dir('late', 'recordings')).filter((f) => f.startsWith('P01')).length === 3, readdirSync(dir('late', 'recordings')));

  // the same while somebody looks, as when a phone is unlocked: its page looks and sends at once, and so does the app each minute
  const wrong: string[] = [];
  mkdirSync(dir('looks')); copyFileSync(dir('spoon', 'talk.json'), dir('looks', 'talk.json'));
  await start('looks', 'stays-0001'); await piece('looks', 'stays-0001', 0, ten.subarray(0, 100));
  const blocks_ = ten.indexOf('moof', 40_000) - 4;          // ended at a whole block it is kept as it is, else with a tail
  for (let i = 0; i < 40; i++) {
    const [take, at] = [`late-${1000 + i}`, i % 2 ? blocks_ : 60_000];
    await start('looks', take); await piece('looks', take, 0, ten.subarray(0, at)); await post('looks', 'end', { take, bytes: at, how: 'cut' });
    let over = false;
    const looking = [async () => { while (!over) await look('looks'); }, async () => { while (!over) await lookAfterTalks(); }, async () => { while (!over) await start('looks', take); }].map((f) => f());
    const [x, y] = await Promise.all([piece('looks', take, at, ten.subarray(at, at + 9000)), piece('looks', take, at, ten.subarray(at, at + 9000))]);
    const z = await piece('looks', take, at + 9000, ten.subarray(at + 9000));
    over = true; await Promise.all(looking);
    const f = dir('looks', `.incoming/${take}.m4a`);
    if ([x.body.have, y.body.have, z.body.have].join() !== [at + 9000, at + 9000, ten.length].join() || !existsSync(f) || !readFileSync(f).equals(ten)) wrong.push(`${take}: ${JSON.stringify([x, y, z])}, ${existsSync(f) ? statSync(f).size : 'no file'}`);
    const p = (await post('looks', 'end', { take, bytes: ten.length, how: 'stop' })).body.parts?.find((q) => q.take === take);
    if (!p || p.cut || !readFileSync(dir('looks', `recordings/${p.id}.m4a`)).equals(ten)) wrong.push(`${take}: ${JSON.stringify(p)}`);
  }
  check('a last piece while the talk is looked at, 40 times: every byte that was answered for is there', wrong.length === 0, wrong);
  check('…and nothing had to be moved aside', !existsSync(dir('looks', '.incoming/aside')));

  // ---- locked in the first seconds, and Go on before the late piece: only the file's head is here, or nothing
  mkdirSync(dir('locked')); copyFileSync(dir('spoon', 'talk.json'), dir('locked', 'talk.json'));
  const lock = async (take: string, head: number, more: object = {}) => { await start('locked', take, more); if (head) await piece('locked', take, 0, ten.subarray(0, head)); const z = await post('locked', 'end', { take, bytes: head, how: 'cut' }); await new Promise((done) => setTimeout(done, 5)); return z.status; };
  /** What a page does with the rest: 410 → begin, go on from `have`, then the end. */
  const later = async (take: string, more: object = {}) => {
    let z = await piece('locked', take, 641, ten.subarray(641));
    if (z.status === 410) { const { have } = (await start('locked', take, more)).body; z = await piece('locked', take, have, ten.subarray(have)); }
    return (await post('locked', 'end', { take, bytes: ten.length, how: 'cut' })).body;
  };
  const stand = (x: TalkView) => x.parts.map((p) => `${p.part} ${p.take}${p.others ? ` and ${p.others.length}` : ''}`).join(', ');
  await record('locked', 'talk-0001', six);
  check('locked twice in a row, with the head alone and with nothing: 422, and set aside', (await lock('lock-0001', 641)) === 422 && (await lock('lock-0002', 0)) === 422);
  e = await record('locked', 'talk-0002', six);
  check('…Go on: a part with a number that nobody had', stand(e.body) === 'P01 talk-0001, P04 talk-0002' && e.body.parts.map((p) => p.n).join() === '1,2', stand(e.body));
  const left = (await post('locked', 'out', { part: 'P01', out: true, rev: e.body.rev })).body;
  check('…left out, it keeps its number, and so do the others', left.parts[0].out === true && left.parts.map((p) => p.n).join() === '1,2');
  await post('locked', 'out', { part: 'P01', out: false, rev: left.rev });
  v = await later('lock-0002'); v = await later('lock-0001');
  check('…then the rest of both, in the other order: each a part of its own, where it was begun', stand(v) === 'P01 talk-0001, P02 lock-0001, P03 lock-0002, P04 talk-0002' && v.parts.every((p) => Math.abs(p.seconds - (p.take.startsWith('lock') ? 10 : 6)) <= 0.1) && v.coming.length === 0, stand(v));
  check('…byte for byte', ['P02', 'P03'].every((p) => readFileSync(dir('locked', `recordings/${p}-1.m4a`)).equals(ten)) && (await play('locked', 'P03-1', { range: 'bytes=0-9' })).status === 206);
  check('one number for a person, without gaps; the ids keep theirs', v.parts.map((p) => p.n).join() === '1,2,3,4');
  await start('locked', 'num-0001', { part: 'P03' }); await start('locked', 'num-0002'); await start('locked', 'num-0003');
  v = await look('locked');
  check('…also for what is on its way: the place it has, or gets', v.coming.map((c) => `${c.part} ${c.n}`).sort().join() === 'P03 3,P05 5,P06 6', v.coming);
  rmSync(dir('locked', '.incoming/num-0001.json')); rmSync(dir('locked', '.incoming/num-0002.json')); rmSync(dir('locked', '.incoming/num-0003.json'));
  await lock('lock-0003', 641, { part: 'P01' }); v = await later('lock-0003', { part: 'P01' });
  check('recorded again, and locked: it is still that part', stand(v) === 'P01 lock-0003 and 1, P02 lock-0001, P03 lock-0002, P04 talk-0002', stand(v));
  await lock('lock-0004', 641);
  // one that was set aside before numbers were kept: its number is another's by now
  const oldOne = dir('locked', '.incoming/lock-0004.refused.json'); writeFileSync(oldOne, JSON.stringify({ ...(JSON.parse(readFileSync(oldOne, 'utf8')) as object), part: 'P04' }));
  v = await later('lock-0004');
  check('…and one whose number was given away already is a part beside that', stand(v).endsWith('P04 talk-0002, P05 lock-0004'), stand(v));

  // two of them, both from before numbers were kept, and both come back before either is a part
  for (const [take, n] of [['lock-0005', 'P05'], ['lock-0006', 'P05']] as const) { await lock(take, 641); const f = dir('locked', `.incoming/${take}.refused.json`); writeFileSync(f, JSON.stringify({ ...(JSON.parse(readFileSync(f, 'utf8')) as object), part: n })); }
  for (const take of ['lock-0005', 'lock-0006']) await start('locked', take);
  const both = (await look('locked')).coming.map((c) => c.part);
  await later('lock-0005'); v = await later('lock-0006');
  check('…two with one number, back at once: a part each', new Set(both).size === 2 && !both.includes('P05') && v.parts.filter((p) => p.take.startsWith('lock-000')).every((p) => !p.others || p.part === 'P01') && v.parts.length === 7, [both, stand(v)]);
  for (const f of [dir('locked', '.incoming')]) rmSync(f, { recursive: true });

  // ---- set aside, and more of it comes
  await start('late', 'late-0002'); await piece('late', 'late-0002', 0, six.subarray(0, 1100)); quiet('late', 'late-0002');
  v = await look('late');
  check('10 minutes, and no whole block yet: set aside', v.parts.length === 1 && v.coming.length === 0 && existsSync(dir('late', '.incoming/late-0002.refused.m4a')));
  h = await start('late', 'late-0002');
  check('…the page comes back: it goes on from there', h.body.have === 1100, h);
  quiet('late', 'late-0002'); await look('late');
  writeFileSync(dir('late', '.incoming/late-0002.m4a'), 'something else'); writeFileSync(dir('late', '.incoming/late-0002.json'), JSON.stringify({ take: 'late-0002', part: 'P02', ext: 'm4a', language: 'en', at: '2026-12-01T10:00:00.000Z' })); quiet('late', 'late-0002'); await look('late');
  check('…set aside twice: beside the first one, never over it', readFileSync(dir('late', '.incoming/late-0002.refused.m4a')).equals(six.subarray(0, 1100)) && readFileSync(dir('late', '.incoming/late-0002.refused-2.m4a'), 'utf8') === 'something else', readdirSync(dir('late', '.incoming')));
  rmSync(dir('late', '.incoming/late-0002.refused-2.m4a'));
  h = await start('late', 'late-0002'); await piece('late', 'late-0002', h.body.have, six.subarray(h.body.have));
  e = await post('late', 'end', { take: 'late-0002', bytes: six.length, how: 'stop' });
  check('…and whole in the end', e.body.parts[1].part === 'P02' && sha(readFileSync(dir('late', 'recordings/P02-1.m4a'))) === sha(six), e.body.parts);

  // ---- what a power cut or a hand leaves: sound that does not say what it is
  for (const [take, left] of [['lost-0001', ''], ['lost-0002', '{"take": "lost-00'], ['lost-0003', undefined]] as const) {
    await start('late', take, { language: 'bg' }); await piece('late', take, 0, six.subarray(0, 60_000 < six.length ? 60_000 : 30_000));
    const n = statSync(dir('late', `.incoming/${take}.m4a`)).size;
    if (left === undefined) rmSync(dir('late', `.incoming/${take}.json`)); else writeFileSync(dir('late', `.incoming/${take}.json`), left);
    h = await start('late', take, { language: 'bg' });
    check(`its .json is ${left === undefined ? 'gone' : left ? 'half written' : 'empty'}: nothing is emptied, and it goes on`, h.status === 200 && h.body.have === n && statSync(dir('late', `.incoming/${take}.m4a`)).size === n, h);
    if (left) rmSync(dir('late', `.incoming/${take}.json`)); else await piece('late', take, n, six.subarray(n));
    if (left) { const then = new Date(Date.now() - 11 * 60_000); utimesSync(dir('late', `.incoming/${take}.m4a`), then, then); await lookAfterTalks(); }
    v = left ? await look('late') : (await post('late', 'end', { take, bytes: six.length, how: 'stop' })).body;
    check('…and is a part, also when its page never comes back', v.parts.at(-1)?.take === take && v.parts.at(-1)?.language === 'bg' && v.coming.length === 0, v.parts.at(-1));
  }

  // its part and its language are a guess until its page says them
  await start('late', 'lost-0004', { part: 'P01', language: 'bg' }); await piece('late', 'lost-0004', 0, six); rmSync(dir('late', '.incoming/lost-0004.json'));
  const guess = (await look('late')).coming[0];
  check('a piece of it: begin once more, so that it can be put right', (await piece('late', 'lost-0004', six.length, Buffer.alloc(4))).status === 410);
  h = await start('late', 'lost-0004', { part: 'P77', language: 'bg' });
  check('looked at first, it seems a new part; its page can not make it a part that is not there', guess.part !== 'P01' && h.status === 404, [guess, h]);
  h = await start('late', 'lost-0004', { part: 'P01', language: 'bg' });
  e = await post('late', 'end', { take: 'lost-0004', bytes: six.length, how: 'stop' });
  check('…but puts right what it is', h.body.have === six.length && e.body.parts[0].take === 'lost-0004' && e.body.parts[0].language === 'bg' && !e.body.parts.some((p) => p.part === guess.part), e.body.parts);
  // sound that nobody can explain, in the place of a recording that is taken up again
  writeFileSync(dir('late', '.incoming/late-0001.m4a'), 'not its sound at all'); writeFileSync(dir('late', '.incoming/late-0001.json'), JSON.stringify({ take: 'late-0001', part: 'P01', ext: 'webm', language: 'en', at: '2026-12-01T10:00:00.000Z' }));
  rmSync(dir('late', '.incoming/late-0001.json'));
  h = await piece('late', 'late-0001', ten.length, Buffer.from([0, 0, 0, 8, 102, 114, 101, 101]));
  const aside = () => (existsSync(dir('late', '.incoming/aside')) ? readdirSync(dir('late', '.incoming/aside')) : []);
  check('…it is moved aside, not taken for the recording and not deleted', h.status === 200 && h.body.have === ten.length + 8 && aside().join() === 'late-0001-1.m4a' && readFileSync(dir('late', '.incoming/aside/late-0001-1.m4a'), 'utf8') === 'not its sound at all', [h, aside()]);
  e = await post('late', 'end', { take: 'late-0001', bytes: ten.length + 8, how: 'stop' });
  copyFileSync(dir('late', 'recordings/P02-1.m4a'), dir('late', '.incoming/aside/known-1.m4a'));
  await lookAfterTalks();
  check('…and taken away only when a kept recording holds the same', aside().join() === 'late-0001-1.m4a' && e.status === 200, aside());

  // ---- a disk that is full, or a Mac that stops, in the middle of a small file
  const { open } = fsp;
  const stops = (at: RegExp, how: string) => { fsp.open = (async (p: string, ...rest: []) => { const fh = await open(p, ...rest); if (at.test(p) && (await fh.stat()).size === 0) { const put = fh.writeFile.bind(fh); fh.writeFile = async (b) => { await put(Buffer.from(b as string).subarray(0, 20)); throw Object.assign(new Error('no space left'), { code: how }); }; } return fh; }) as never; };
  mkdirSync(dir('full')); copyFileSync(dir('spoon', 'talk.json'), dir('full', 'talk.json'));
  const small = /\/(?:\.half-\w+|page\.json|talk\.json|take-\d+\.json)$/;
  stops(small, 'ENOSPC');
  h = await start('full', 'take-0001');
  const none = await make({ title: 'x' });
  check('full while it begins: said, and nothing is half there', h.status === 507 && h.body.error?.startsWith('Your Mac has no room') === true && none.status === 507 && readdirSync(dir('full', '.incoming')).length === 0, [h, none, existsSync(dir('full', '.incoming')) && readdirSync(dir('full', '.incoming'))]);
  fsp.open = open;
  h = await start('full', 'take-0001'); await piece('full', 'take-0001', 0, six);
  stops(small, 'ENOSPC');
  h = await post('full', 'end', { take: 'take-0001', bytes: six.length, how: 'stop' });
  check('…while the first page.json is written: the same', h.status === 507 && !existsSync(dir('full', 'page.json')) && statSync(dir('full', '.incoming/take-0001.m4a')).size === six.length, h);
  fsp.open = open;
  e = await post('full', 'end', { take: 'take-0001', bytes: six.length, how: 'stop' });
  check('…then there is room: all goes on, and nothing is there twice', e.status === 200 && e.body.parts[0].id === 'P01-1' && readdirSync(dir('full', 'recordings')).join() === 'P01-1.m4a', e);
  const was_ = readFileSync(dir('full', 'page.json'), 'utf8');
  stops(small, 'EIO');
  h = await post('full', 'out', { part: 'P01', out: true, rev: 0 });
  check('…while a later one is: the one before stays', h.status === 500 && readFileSync(dir('full', 'page.json'), 'utf8') === was_, h);
  fsp.open = open;
  // the original goes last: by then its recording is there and in the list
  const { rm } = fsp;
  const at: boolean[] = [];
  fsp.rm = (async (p: string, ...rest: []) => { if (p.endsWith('take-0002.m4a')) at.push(readFileSync(dir('full', 'page.json'), 'utf8').includes('P02-1') && readFileSync(dir('full', 'recordings/P02-1.m4a')).equals(ten)); return rm(p, ...rest); }) as never;
  await record('full', 'take-0002', ten);
  fsp.rm = rm;
  check('the original goes last, once its recording is there and in the list', at.length === 1 && at[0], at);
  writeFileSync(dir('full', 'recordings/.P01-1.m4a.harness-partial-77'), 'x'); writeFileSync(dir('full', '.half-abc'), 'x'); writeFileSync(dir('full', '.half-new'), 'x');
  for (const f of ['recordings/.P01-1.m4a.harness-partial-77', '.half-abc']) utimesSync(dir('full', f), new Date(0), new Date(0));
  await lookAfterTalks();
  check('what a kill left half written is cleared away, not what is being written', readdirSync(dir('full', 'recordings')).join() === 'P01-1.m4a,P02-1.m4a' && readdirSync(dir('full')).filter((f) => f.startsWith('.half')).join() === '.half-new', readdirSync(dir('full')));

  // ---- links in the folder
  const out = path.join(root, 'elsewhere'); mkdirSync(out);
  const talk = (slug: string) => { mkdirSync(dir(slug), { recursive: true }); copyFileSync(dir('spoon', 'talk.json'), dir(slug, 'talk.json')); };
  const outside = () => JSON.stringify(all(out));
  writeFileSync(path.join(out, 'secret.txt'), 'a secret of the owner\'s'); copyFileSync(dir('spoon', 'talk.json'), path.join(out, 'talk.json')); writeFileSync(path.join(out, 'page.json'), JSON.stringify({ version: 1, rev: 0, parts: [] }));
  const there = outside();
  talk('link-1'); await record('link-1', 'take-0001', six); rmSync(dir('link-1', 'recordings/P01-1.m4a')); symlinkSync(path.join(out, 'secret.txt'), dir('link-1', 'recordings/P01-1.m4a'));
  const served = await play('link-1', 'P01-1');
  check('a recording that is a link: not served', served.status === 422 && !(await served.text()).includes('a secret'), served.status);
  talk('link-2'); await start('link-2', 'take-0001'); rmSync(dir('link-2', '.incoming/take-0001.m4a'), { force: true }); symlinkSync(path.join(out, 'secret.txt'), dir('link-2', '.incoming/take-0001.m4a'));
  check('sound on its way that is a link: nothing emptied, nothing added', (await piece('link-2', 'take-0001', 0, six)).status === 422 && (rmSync(dir('link-2', '.incoming/take-0001.json')), (await start('link-2', 'take-0001')).status) === 422 && outside() === there);
  for (const [slug, folder] of [['link-3', '.incoming'], ['link-4', 'recordings']] as const) {
    talk(slug); symlinkSync(out, dir(slug, folder));
    const s = [(await start(slug, 'take-0001')).status, (await piece(slug, 'take-0001', 0, six)).status, (await post(slug, 'end', { take: 'take-0001', bytes: six.length, how: 'stop' })).status];
    check(`${folder} that is a link: nothing is written through it`, s.at(-1) === 422 && outside() === there, s);
  }
  for (const [slug, file] of [['link-5', 'page.json'], ['link-6', 'talk.json']] as const) {
    if (file === 'talk.json') mkdirSync(dir(slug)); else talk(slug);
    symlinkSync(path.join(out, file), dir(slug, file));
    check(`${file} that is a link: not read, not written`, (await got(scoped(() => one.GET(new Request(HOST), { params: Promise.resolve({ slug }) } as never)))).status === 422 && (await start(slug, 'take-0001')).status === 422 && outside() === there);
  }

  // a page.json that names a file somewhere else
  talk('named'); await record('named', 'take-0001', six); const good_ = readFileSync(dir('named', 'page.json'), 'utf8');
  for (const [from, to] of [['recordings/P01-1.m4a', '../../../elsewhere/secret.txt'], ['"P01-1"', '"../P01-1"'], ['recordings/P01-1.m4a', 'recordings/../page.json']]) {
    writeFileSync(dir('named', 'page.json'), good_.replaceAll(from, to));
    check(`page.json says ${to}: not followed`, (await play('named', 'P01-1')).status === 422 && 'error' in (await look('named')) && outside() === there);
  }

  // a folder that becomes a link after it was looked at, and before the file in it is opened
  talk('link-7'); await start('link-7', 'take-0001'); await piece('link-7', 'take-0001', 0, six.subarray(0, 1000)); await start('link-7', 'take-0002'); await piece('link-7', 'take-0002', 0, six); await post('link-7', 'end', { take: 'take-0002', bytes: six.length, how: 'stop' });
  writeFileSync(path.join(out, 'take-0001.m4a'), 'x'.repeat(1000)); writeFileSync(path.join(out, 'P02-1.m4a'), 'a secret of the owner\'s');
  const then_ = outside();
  const swapped = (folder: string, file: RegExp) => { fsp.open = (async (p: string, ...rest: []) => { if (!file.test(p) || !p.includes('link-7')) return open(p, ...rest); const [a, b] = [dir('link-7', folder), dir('link-7', `${folder}-real`)]; renameSync(a, b); symlinkSync(out, a); try { return await open(p, ...rest); } finally { rmSync(a); renameSync(b, a); } }) as never; };
  swapped('.incoming', /take-0001\.m4a$/);
  h = await piece('link-7', 'take-0001', 1000, six.subarray(1000));
  check('a folder swapped for a link in between: nothing is written outside', h.status === 422 && outside() === then_, h);
  fsp.open = open;
  h = await piece('link-7', 'take-0001', 1000, six.subarray(1000));
  check('…and all goes on after it', h.status === 200 && h.body.have === six.length, h);
  for (const f of ['take-0001.m4a', 'P02-1.m4a']) rmSync(path.join(out, f));

  // ---- the app stopped while it kept one
  await start('spoon', 'take-0007'); await piece('spoon', 'take-0007', 0, six);
  copyFileSync(dir('spoon', '.incoming/take-0007.m4a'), dir('spoon', 'recordings/P07-1.m4a'));
  e = await post('spoon', 'end', { take: 'take-0007', bytes: six.length, how: 'stop' });
  check('its file was there, and not in the list: that one, not a second', e.body.parts[5].id === 'P07-1' && !existsSync(dir('spoon', 'recordings/P07-2.m4a')), e.body.parts[5]);
  writeFileSync(dir('spoon', '.incoming/take-0007.m4a'), six); writeFileSync(dir('spoon', '.incoming/take-0007.json'), JSON.stringify({ take: 'take-0007', part: 'P07', ext: 'm4a', language: 'en', at: '2026-12-01T10:00:00.000Z' })); quiet('spoon', 'take-0007');
  v = await look('spoon');
  check('in the list, and still on its way: only tidied up', v.parts[5].id === 'P07-1' && v.parts[5].others === undefined && v.coming.length === 0 && readdirSync(dir('spoon', '.incoming')).join() === 'take-0005.refused.json', v);

  // ---- recorded again
  e = await record('spoon', 'again-001', six, { part: 'P01' });
  check('recorded again: the new one counts, though it is shorter; the old one stays', e.body.parts.length === 6 && e.body.parts[0].id === 'P01-2' && Math.abs(e.body.parts[0].seconds - 6) <= 0.1 && e.body.parts[0].others?.[0].id === 'P01-1' && Buffer.from(await (await play('spoon', 'P01-1')).arrayBuffer()).equals(ten), e.body.parts[0]);
  await start('spoon', 'again-002', { part: 'P01' });
  check('…while another is on its way the old one counts', (await look('spoon')).parts[0].id === 'P01-2');
  await piece('spoon', 'again-002', 0, ten.subarray(0, 30_000));
  e = await post('spoon', 'end', { take: 'again-002', bytes: 30_000, how: 'cut' });
  check('…cut off by a call, and shorter: here, and the old one still counts', e.body.parts[0].id === 'P01-2' && e.body.parts[0].others?.length === 2 && e.body.parts[0].others[1].cut === true, e.body.parts[0]);
  e = await record('spoon', 'again-003', ten, { part: 'P01', how: 'cut' });
  check('…cut off, and longer: it counts', e.body.parts[0].id === 'P01-4' && e.body.parts[0].cut === true, e.body.parts[0]);
  check('no such part to record again', (await start('spoon', 'again-004', { part: 'P77' })).status === 404 && (await start('spoon', 'again-004', { part: '../P1' })).status === 400);

  // ---- what the phone did, as the page tells it
  mkdirSync(dir('seen')); writeFileSync(dir('seen', 'talk.json'), JSON.stringify({ version: 1, title: 'The dark', ask: [], language: 'en', made: '2026-12-29T09:00:00.000Z' }));
  const sees = { by: 'Chrome 143 on iOS 18.5', seconds: 87, hidden: [[10, 83]], muted: [[10, 84]], still: [[11, 83.1]], lock: [[0, 'on'], [10, 'taken back'], [83, 'refused: NotAllowedError']], dark: { pieces: 1, bytes: 4000 }, bytes: 9000, end: 'stop' };
  const seenIn = (n: number) => (JSON.parse(readFileSync(dir('seen', 'page.json'), 'utf8')) as { parts: { recordings: { seen?: unknown }[] }[] }).parts[n].recordings[0].seen;
  await start('seen', 'seen-0001'); await piece('seen', 'seen-0001', 0, six);
  e = await post('seen', 'end', { take: 'seen-0001', bytes: six.length, how: 'stop', seen: sees });
  check('what the phone did stands with the recording, and not on the page', e.status === 200 && JSON.stringify(seenIn(0)) === JSON.stringify(sees) && !JSON.stringify(e.body).includes('NotAllowed'), seenIn(0));
  await start('seen', 'seen-0002'); await piece('seen', 'seen-0002', 0, six);
  e = await post('seen', 'end', { take: 'seen-0002', bytes: six.length, how: 'cut', seen: { by: '<b>x</b>'.repeat(99), seconds: 'long', hidden: [[1, 'x'], 'no', [-1]], lock: Array.from({ length: 999 }, () => [1, 'on']), dark: 7, words: 'secret' } });
  const strange = seenIn(1) as typeof sees & { words?: string };
  check('…only numbers and a few short words of it, whatever came', e.status === 200 && strange.by.length <= 60 && !/[<>]/.test(strange.by) && strange.seconds === 0 && JSON.stringify(strange.hidden) === '[[1]]' && strange.lock.length === 60 && strange.dark.bytes === 0 && strange.words === undefined, strange);

  // ---- recorded again, and called off: never in the old one's place, however long it is
  mkdirSync(dir('off')); writeFileSync(dir('off', 'talk.json'), JSON.stringify({ version: 1, title: 'The lid', ask: [], language: 'en', made: '2026-12-29T09:00:00.000Z' }));
  await record('off', 'off-00001', six);
  // an hour ago: what is recorded again here is later, also when quiet() puts it back 11 minutes
  writeFileSync(dir('off', 'page.json'), readFileSync(dir('off', 'page.json'), 'utf8').replace(/"at": "[^"]+"/, `"at": "${new Date(Date.now() - 3_600_000).toISOString()}"`));
  const again = { ext: 'm4a', language: 'en', part: 'P01' };
  const counts = (x: TalkView) => `${x.parts[0].id} of ${1 + (x.parts[0].others?.length ?? 0)}`;
  await start('off', 'off-00002', again); await piece('off', 'off-00002', 0, ten.subarray(0, 30_000));
  h = await start('off', 'off-00002', { ...again, spare: true });
  check('called off while it runs: the Mac takes note, and it goes on from what is here', h.status === 200 && h.body.have === 30_000 && (JSON.parse(readFileSync(dir('off', '.incoming/off-00002.json'), 'utf8')) as { spare?: boolean }).spare === true, h);
  await piece('off', 'off-00002', 30_000, ten.subarray(30_000));
  e = await post('off', 'end', { take: 'off-00002', bytes: ten.length, how: 'stop' });
  check('…it came whole, and is longer: kept beside, and the old one counts', counts(e.body) === 'P01-1 of 2' && e.body.parts[0].others?.[0].cut === undefined, e.body.parts);
  await start('off', 'off-00003', { ...again, spare: true }); await piece('off', 'off-00003', 0, ten); quiet('off', 'off-00003');
  check('…its page is gone, and it is closed after 10 minutes: the same', counts(await look('off')) === 'P01-1 of 3', (await look('off')).parts);
  await start('off', 'off-00004', again); await piece('off', 'off-00004', 0, ten); e = await post('off', 'end', { take: 'off-00004', bytes: ten.length, how: 'cut' });
  check('…kept before the Mac heard of it: it counts', counts(e.body) === 'P01-4 of 4', e.body.parts);
  h = await start('off', 'off-00004', { ...again, spare: true });
  check('…and then it hears of it: the one before counts again', h.body.have === ten.length && counts(await look('off')) === 'P01-1 of 4', (await look('off')).parts);
  const more = Buffer.concat([ten, blocks('more.m4a', 4)]);
  await piece('off', 'off-00004', ten.length, more.subarray(ten.length)); e = await post('off', 'end', { take: 'off-00004', bytes: more.length, how: 'stop' });
  check('…more of it comes: still beside', e.body.parts[0].id === 'P01-1', e.body.parts);
  e = await post('off', 'use', { part: 'P01', id: 'P01-2', rev: e.body.rev });
  await start('off', 'off-00002', { ...again, spare: true });
  check('the owner wants it after all: it counts, and the note said twice changes nothing', (await look('off')).parts[0].id === 'P01-2');
  // back to the last one that was not called off itself, and left out again if it was
  mkdirSync(dir('off-2')); writeFileSync(dir('off-2', 'talk.json'), readFileSync(dir('off', 'talk.json')));
  await record('off-2', 'off-10001', six); await record('off-2', 'off-10002', ten, again); await record('off-2', 'off-10003', ten, again);
  await start('off-2', 'off-10002', { ...again, spare: true });
  check('one in between is called off late: nothing changes', counts(await look('off-2')) === 'P01-3 of 3');
  await start('off-2', 'off-10003', { ...again, spare: true });
  check('…then the one that counts: back to the last that was not called off', counts(await look('off-2')) === 'P01-1 of 3', (await look('off-2')).parts);
  e = await post('off-2', 'out', { part: 'P01', out: true, rev: (await look('off-2')).rev });
  e = await record('off-2', 'off-10004', ten, again);
  check('left out, and recorded again: back in', e.body.parts[0].id === 'P01-4' && !e.body.parts[0].out);
  await start('off-2', 'off-10004', { ...again, spare: true });
  check('…and that was called off: the old one counts, and is left out as it was', counts(await look('off-2')) === 'P01-1 of 4' && (await look('off-2')).parts[0].out === true, (await look('off-2')).parts);
  e = await post('off-2', 'use', { part: 'P01', id: 'P01-4', rev: (await look('off-2')).rev });
  await start('off-2', 'off-10004', { ...again, spare: true });
  check('…chosen by the owner: an old note that comes once more takes nothing back', counts(await look('off-2')) === 'P01-4 of 4');
  await record('off-2', 'off-10005', ten, again); await start('off-2', 'off-10005', { ...again, spare: true });
  check('…and one called off after that gives back the one they chose', counts(await look('off-2')) === 'P01-4 of 5', (await look('off-2')).parts);
  await record('off', 'off-00005', six); await start('off', 'off-00005', { ext: 'm4a', language: 'en', spare: true });
  check('the only recording of a part counts, whatever is said', (await look('off')).parts[1].id === 'P02-1');
  check('…and it is yes or nothing', (await start('off', 'off-00006', { spare: 'no' })).status === 400);

  // ---- the presses
  v = await look('spoon');
  const rev = v.rev;
  check('recordings raise no rev: a page that saw none of them can press', rev === 0);
  e = await post('spoon', 'out', { part: 'P02', out: true, rev });
  check('left out', e.status === 200 && e.body.parts[1].out === true && e.body.rev === rev + 1, e);
  const old = await post('spoon', 'out', { part: 'P03', out: true, rev });
  check('an older page: refused, look again', old.status === 409 && old.body.stale === true && !(await look('spoon')).parts[2].out, old);
  e = await post('spoon', 'out', { part: 'P02', out: false, rev: rev + 1 });
  check('…and back in', e.body.parts[1].out === undefined);
  e = await post('spoon', 'use', { part: 'P01', id: 'P01-1', rev: rev + 2 });
  check('an earlier recording counts again', e.body.parts[0].id === 'P01-1' && e.body.parts[0].others?.length === 3, e.body.parts[0]);
  e = await post('spoon', 'language', { language: 'en', rev: rev + 3 });
  e = await post('spoon', 'language', { part: 'P03', language: 'en', rev: rev + 4 });
  check('the language of the next part, and of one that is there', e.body.language === 'en' && e.body.parts[2].language === 'en', e.body);
  await post('spoon', 'out', { part: 'P01', out: true, rev: rev + 5 });
  e = await record('spoon', 'again-005', six, { part: 'P01' });
  check('left out, then recorded again: it is wanted after all', e.body.parts[0].out === undefined && e.body.parts[0].id === 'P01-5', e.body.parts[0]);
  const now = (await look('spoon')).rev;
  for (const [what, body, status] of [['out', { part: 'P99', out: true }, 404], ['out', { part: 'P01' }, 400], ['use', { part: 'P01', id: 'P02-1' }, 400], ['language', { language: 'xx' }, 400], ['nothing', {}, 404], ['constructor', {}, 404]] as [string, object, number][])
    check(`refused: ${what} ${JSON.stringify(body)}`, (await post('spoon', what, { ...body, rev: now })).status === status);
  for (const what of ['begin', 'end', 'out', 'done']) check(`not from the page: ${what}`, (await post('spoon', what, { take: 'take-9999', rev: now }, { host: PAGE.host })).status === 403);
  check('…nor a piece', (await piece('spoon', 'take-0001', 0, ten.subarray(0, 10), { ...PAGE, 'sec-fetch-site': 'cross-site' })).status === 403);

  // ---- done
  await start('spoon', 'take-0008'); await piece('spoon', 'take-0008', 0, ten.subarray(0, cut));
  e = await post('spoon', 'done', { rev: now });
  check('done: what was on its way is in, with what came', e.status === 200 && e.body.done && !e.body.complete && e.body.coming.length === 0 && e.body.parts[6].cut === true, e.body.parts[6]);
  await start('spoon', 'take-0008'); await piece('spoon', 'take-0008', cut, ten.subarray(cut));
  e = await post('spoon', 'end', { take: 'take-0008', bytes: ten.length, how: 'stop' });
  check('…its rest comes later: in, and still done', e.body.done && e.body.parts[6].id === 'P08-2' && !e.body.parts[6].cut, e.body.parts[6]);
  e = await record('spoon', 'take-0009', six);
  check('another part opens the talk again', !e.body.done && e.body.parts.length === 8);
  l = await got<TalkList>(scoped(() => list.GET()));
  const card = l.body.talks.find((t) => t.slug === 'spoon')!;
  check('the list: parts and seconds of what counts, the newest first', card.parts === 8 && card.state === 'open' && Math.abs(card.seconds - e.body.parts.reduce((s, p) => s + p.seconds, 0)) < 0.2 && l.body.talks.at(-1)!.slug.startsWith('spoon'), l.body);

  // ---- what is no sound recording
  const no = async (take: string, file: Buffer, ext = 'm4a') => (await record('bad', take, file, { ext })).status;
  mkdirSync(dir('bad')); copyFileSync(dir('spoon', 'talk.json'), dir('bad', 'talk.json'));
  check('refused by what it is, not by its name: text, a playlist, a film, two tracks, another kind', (await Promise.all([
    no('bad-00001', Buffer.from('hello, this is no sound at all')), no('bad-00002', Buffer.from(`#EXTM3U\n#EXTINF:1,\nfile://${path.join(root, 'ten.m4a')}\n`)),
    no('bad-00003', made('film.mp4', '-i', 'testsrc=d=1', '-pix_fmt', 'yuv420p')), no('bad-00004', made('two.m4a', '-i', 'sine=300:d=1', '-f', 'lavfi', '-i', 'sine=400:d=1', '-map', '0', '-map', '1')),
  ])).every((x) => x === 422) && (await no('bad-00005', made('a.aiff', '-i', 'sine=300:d=1'))) === 422);
  check('…no part, and all of them set aside as they came', (await look('bad')).parts.length === 0 && !existsSync(dir('bad', 'recordings')) && readFileSync(dir('bad', '.incoming/bad-00001.refused.m4a'), 'utf8').startsWith('hello'));
  check('nothing in it: refused, begin again', (await start('bad', 'bad-00006')).status === 200 && (await post('bad', 'end', { take: 'bad-00006', bytes: 0, how: 'stop' })).status === 422 && (await post('bad', 'end', { take: 'bad-00006', bytes: 0, how: 'stop' })).status === 410);
  e = await record('bad', 'bad-00007', webm);
  check('its name is wrong and the sound is good: kept as what it is', e.status === 200 && existsSync(dir('bad', 'recordings/P07-1.webm')), e);

  // ---- limits
  for (const take of ['', 'short', '../../../x', 'take/0001', 'x'.repeat(65), 'take.0001', 7]) check(`no recording of the page's: "${String(take).slice(0, 12)}"`, (await start('bad', take as string)).status === 400 && (await post('bad', 'end', { take, bytes: 1, how: 'stop' })).status === 400);
  check('…another kind, no language, no way to end', (await start('bad', 'bad-00008', { ext: 'ogg' })).status === 400 && (await start('bad', 'bad-00008', { language: 'xx' })).status === 400 && (await post('bad', 'end', { take: 'bad-00008', bytes: 1, how: 'x' })).status === 400);
  check('…a piece of one that was never begun', (await piece('bad', 'bad-00008', 0, six)).status === 410);
  await start('bad', 'bad-00009');
  for (const offset of ['', '-1', 'x', '1e3', '1.5']) check(`…a piece that begins at "${offset}"`, (await piece('bad', 'bad-00009', offset, six.subarray(0, 10))).status === 400);
  check('…a piece over 4 MB, said by its header or by its size', (await piece('bad', 'bad-00009', 0, new Uint8Array(PIECE_BYTES + 1))).status === 413 && (await piece('bad', 'bad-00009', 0, six.subarray(0, 10), { ...PAGE, 'content-length': String(PIECE_BYTES + 1) })).status === 413 && (await look('bad')).coming[0].bytes === 0);
  check('…one of exactly 4 MB is in', (await piece('bad', 'bad-00009', 0, new Uint8Array(PIECE_BYTES))).body.have === PIECE_BYTES);
  truncateSync(dir('bad', '.incoming/bad-00009.m4a'), LIMITS.bytes - 5);
  h = await piece('bad', 'bad-00009', LIMITS.bytes - 5, new Uint8Array(6));
  check('…a recording over 200 MB: said, with what is here', h.status === 413 && h.body.have === LIMITS.bytes - 5, h);
  rmSync(dir('bad', '.incoming'), { recursive: true });
  for (let i = 0; i < 4; i++) await start('bad', `four-000${i}`);
  h = await start('bad', 'four-0004');
  check('four on their way, each a part of its own; a fifth waits', h.status === 409 && h.body.have === undefined && new Set((await look('bad')).coming.map((c) => c.part)).size === 4, h);
  quiet('bad', 'four-0002');
  check('…unless one of them is silent: that one is closed', (await start('bad', 'four-0004')).status === 200 && !(await look('bad')).coming.some((c) => c.take === 'four-0002'));
  const soon = (take: string) => { const f = dir('bad', '.incoming', `${take}.json`); writeFileSync(f, JSON.stringify({ ...(JSON.parse(readFileSync(f, 'utf8')) as object), at: new Date(Date.now() - 90_000).toISOString() })); };
  soon('four-0003');
  check('…after a minute already, when another wants to begin', (await start('bad', 'four-0005')).status === 200 && (await look('bad')).coming.length === 4 && !(await look('bad')).coming.some((c) => c.take === 'four-0003'));
  rmSync(dir('bad', '.incoming'), { recursive: true });
  const page = JSON.parse(readFileSync(dir('bad', 'page.json'), 'utf8')) as { parts: { part: string; counts: string; recordings: object[] }[] };
  writeFileSync(dir('bad', 'page.json'), JSON.stringify({ ...page, parts: Array.from({ length: 50 }, (_, i) => ({ ...page.parts[0], part: `P${String(i + 1).padStart(2, '0')}` })) }));
  check('50 parts: no more, but one of them can be recorded again', (await start('bad', 'fifty-001')).status === 409 && (await start('bad', 'fifty-001', { part: 'P50' })).status === 200);

  // ---- the disk
  const { statfs } = fsp;
  const free = (bytes: number) => { fsp.statfs = (async () => ({ bavail: bytes / 4096, bsize: 4096 })) as never; };
  await start('spoon', 'take-0010');
  const bytes1 = (await look('spoon')).parts[1];
  free(0.9e9);
  h = await piece('spoon', bytes1.take, statSync(dir('spoon', `recordings/${bytes1.id}.m4a`)).size, Buffer.alloc(100));
  check('no room: one that ended is not taken up again, which can take all of it once more; the page hears what is here', h.status === 507 && h.body.have === statSync(dir('spoon', `recordings/${bytes1.id}.m4a`)).size, h);
  h = await start('spoon', 'take-0011');
  check('under 1 GB free: none begins, the page says why, and can say it before', h.status === 507 && h.body.error === 'Your Mac has no room for a recording. Free some space first.' && (await look('spoon')).room === false, h);
  check('…one that was begun goes on', (await piece('spoon', 'take-0010', 0, six)).status === 200 && (await post('spoon', 'end', { take: 'take-0010', bytes: six.length, how: 'stop' })).status === 200);
  fsp.statfs = statfs;

  // ---- an ffprobe that hangs
  const hangs = (on: boolean) => (on ? writeFileSync(path.join(root, 'hangs'), '') : rmSync(path.join(root, 'hangs')));
  const timed = async <T>(run: () => Promise<T>): Promise<[T, number]> => { const t = Date.now(); return [await run(), Date.now() - t]; };
  // the times are far from each other, as the gates run four checks at once
  process.env.HARNESS_RECORD_PROBE_MS = '2000';
  mkdirSync(dir('blind')); copyFileSync(dir('spoon', 'talk.json'), dir('blind', 'talk.json'));
  await start('blind', 'take-0001'); await piece('blind', 'take-0001', 0, six);
  hangs(true);
  const [stuck, took] = await timed(() => post('blind', 'end', { take: 'take-0001', bytes: six.length, how: 'stop' }));
  check('it is stopped at its limit, though it does not listen; the recording stays as it is', stuck.status === 409 && stuck.body.have === undefined && took < 10_000 && statSync(dir('blind', '.incoming/take-0001.m4a')).size === six.length, [stuck, took]);
  const asked = () => readFileSync(path.join(root, 'asked'), 'utf8').length / 2;
  for (const n of [2, 3, 4]) { const take = `take-000${n}`; await start('blind', take); await piece('blind', take, 0, six); quiet('blind', take); }
  await start('spoon', 'take-0013');
  const G_ = globalThis as unknown as { __hhTalkProbe: { until: number } };
  G_.__hhTalkProbe.until = 0;
  const before_ = asked();
  const [, looked] = await timed(async () => { await look('blind'); await look('blind'); await lookAfterTalks(); await post('blind', 'end', { take: 'take-0001', bytes: six.length, how: 'stop' }); });
  const [p1, quick] = await timed(() => piece('blind', 'take-0002', six.length, Buffer.alloc(10)));
  check('three quiet ones, four looks: one try, and then a minute without; a piece is taken at once', asked() === before_ + 1 && p1.status === 200 && quick < 1500 && (await look('blind')).coming.length === 4, [asked() - before_, looked, p1, quick]);
  const cp = (await import('node:child_process')).default;
  const { execFile } = cp;
  cp.execFile = (() => ({})) as never; syncBuiltinESMExports();
  const [never, waited] = await timed(() => soundOf(path.join(root, 'six.m4a')).then(() => 'read', (x: Error) => x.message));
  cp.execFile = execFile; syncBuiltinESMExports();
  check('one that cannot be ended at all: nobody waits for it longer', never.includes('ffprobe did not run') && waited < 10_000, [never, waited]);
  hangs(false);
  delete process.env.HARNESS_RECORD_PROBE_MS;
  G_.__hhTalkProbe.until = 0;
  v = await look('blind');
  check('…and once it runs again all of them are kept', v.parts.length === 2 && v.coming.length === 2 && (await post('blind', 'end', { take: 'take-0001', bytes: six.length, how: 'stop' })).status === 200, [v.parts.map((p) => p.take), v.coming]);

  // ---- broken files, and other folders
  const before = readFileSync(dir('spoon', 'page.json'), 'utf8');
  await start('spoon', 'take-0012');
  writeFileSync(dir('spoon', 'page.json'), before.slice(0, 40));
  h = await piece('spoon', 'take-0012', 0, six);
  check('a broken page.json: said in words, and a recording that runs still comes in', 'error' in (await look('spoon')) && h.status === 200 && h.body.have === six.length, h);
  check('…it is not written over', (await post('spoon', 'end', { take: 'take-0012', bytes: six.length, how: 'stop' })).status === 422 && readFileSync(dir('spoon', 'page.json'), 'utf8') === before.slice(0, 40));
  writeFileSync(dir('spoon', 'page.json'), before);
  check('…mended: nothing was lost', (await post('spoon', 'end', { take: 'take-0012', bytes: six.length, how: 'stop' })).body.parts.at(-1)?.take === 'take-0012');
  symlinkSync(path.join(root, 'elsewhere'), dir('linked'));
  check('a link to another folder is no talk', (await start('linked', 'take-0001')).status === 404 && outside() === there);
  const names = readdirSync(root).filter((f) => !/\.(m4a|webm|mp4|wav|mp3|aiff|png)$|^(ffprobe|asked)$/.test(f)).sort();
  check('nothing was written outside the talks but the app\'s own log', names.join() === 'assets,elsewhere,harness' && readdirSync(path.join(root, 'assets')).join() === 'talks' && readdirSync(path.join(root, 'harness')).join() === 'writes.log', names);
  const was = all(dir('spoon', 'recordings'));
  await post('spoon', 'out', { part: 'P02', out: true, rev: (await look('spoon')).rev });
  check('no press touches a recording', JSON.stringify(all(dir('spoon', 'recordings'))) === JSON.stringify(was) && statSync(dir('spoon', 'recordings/P02-1.m4a')).size === six.length);
  // ---- made elsewhere (#251): picked on the page, or handed in by the director
  mkdirSync(dir('else')); copyFileSync(dir('spoon', 'talk.json'), dir('else', 'talk.json'));
  const [memo, wav, mp3] = [made('memo.m4a', '-i', 'sine=300:d=7', '-c:a', 'aac'), made('memo.wav', '-i', 'sine=350:d=3'), made('memo.mp3', '-i', 'sine=400:d=4')];
  const lossless = made('alac.m4a', '-i', 'sine=300:d=2', '-c:a', 'alac');
  const cover = (() => { made('cover.png', '-i', 'color=red:s=64x64:d=1', '-frames:v', '1'); const f = path.join(root, 'cover.mp3'); execFileSync(ffmpegBin(), ['-y', '-v', 'error', '-i', path.join(root, 'memo.mp3'), '-i', path.join(root, 'cover.png'), '-map', '0', '-map', '1', '-c:a', 'copy', '-disposition:v', 'attached_pic', f]); return readFileSync(f); })();
  const kept_ = (rel: string, what: Buffer) => existsSync(dir('else', rel)) && readFileSync(dir('else', rel)).equals(what);
  for (const [i, [what, file, ext, s]] of ([['a voice memo, its list at the end', memo, 'm4a', 7], ['a lossless one', lossless, 'm4a', 2], ['wav', wav, 'wav', 3], ['mp3', mp3, 'mp3', 4], ['mp3 with a cover', cover, 'mp3', 4]] as const).entries()) {
    e = await record('else', `else-000${i}`, file, { ext, file: true });
    const id = `P0${i + 1}-1`;
    check(`a file becomes a part, byte for byte: ${what}`, e.status === 200 && Math.abs(e.body.parts[i].seconds - s) < 0.2 && kept_(`recordings/${id}.${ext}`, file) && (await play('else', id)).headers.get('content-type')?.startsWith('audio/') === true, e.body);
  }
  await start('else', 'else-0010', { file: true }); await piece('else', 'else-0010', 0, memo.subarray(0, 9000)); quiet('else', 'else-0010');
  check('half of one, and its page is gone: no part', (await look('else')).parts.length === 5 && existsSync(dir('else', '.incoming/else-0010.refused.m4a')));
  h = await start('else', 'else-0010', { file: true });
  await piece('else', 'else-0010', h.body.have, memo.subarray(h.body.have));
  e = await post('else', 'end', { take: 'else-0010', bytes: memo.length, how: 'stop' });
  check('…the page is there again: it goes on, and is whole', h.body.have === 9000 && e.status === 200 && kept_('recordings/P06-1.m4a', memo), [h, e]);
  const refused = async (take: string, file: Buffer, more: object = {}) => { const x = await record('else', take, file, { file: true, ...more }); return [x.status, x.body.error].join(' '); };
  const why = await Promise.all([refused('else-0011', readFileSync(path.join(root, 'two.m4a'))), refused('else-0012', readFileSync(path.join(root, 'film.mp4'))), refused('else-0013', Buffer.from('no sound at all, by the name of mp3'), { ext: 'mp3' })]);
  check('refused, with what to do: several tracks, a video that is called m4a, no sound', /^422 .*more than one track.*not as Editable/.test(why[0]) && /^422 That is a video/.test(why[1]) && /^422 .*m4a, mp3 and wav work/.test(why[2]) && (await look('else')).parts.length === 6, why);
  const { pythonBin: python_ } = await import('../src/server/config');
  const add = (f: string) => { try { return execFileSync(python_(), [path.resolve('studio/tools/voices/talk.py'), 'add', '--talk', 'else', path.join(root, f)], { encoding: 'utf8', stdio: 'pipe' }); } catch (x) { return `no: ${(x as { stderr: string }).stderr}`; } };
  const box = () => readdirSync(dir('else', 'inbox')).sort();
  await post('else', 'done', { rev: (await look('else')).rev });
  made('handed.m4a', '-i', 'sine=700:d=5', '-c:a', 'aac'); add('handed.m4a');
  writeFileSync(dir('else', 'inbox/.half-abc123'), memo.subarray(0, 9000)); writeFileSync(dir('else', 'inbox/by-hand.m4a'), memo.subarray(0, 9000));
  await lookAfterTalks();
  v = await look('else');
  check('handed in by the director, with no page: a part, and the owner is still done', v.parts.length === 7 && v.parts[6].seconds > 4.8 && v.parts[6].cut === undefined && v.done && kept_(`recordings/${v.parts[6].id}.m4a`, readFileSync(path.join(root, 'handed.m4a'))), v.parts);
  check('…half of a copy, and what nobody handed in: left alone', box().join() === '.half-abc123,by-hand.m4a', box());
  add('handed.m4a'); await lookAfterTalks();
  check('…the same once more is no other part', (await look('else')).parts.length === 7 && box().length === 2, box());
  // four within a moment, and a link and a folder that are called like one
  const four = [1.2, 1.4, 1.6, 1.8]; four.forEach((d, i) => { made(`in-${i}.wav`, '-i', `sine=${500 + 50 * i}:d=${d}`); add(`in-${i}.wav`); });
  symlinkSync(path.join(root, 'memo.m4a'), dir('else', 'inbox/added-000000000001.m4a')); mkdirSync(dir('else', 'inbox/added-000000000002.m4a'));
  await lookAfterTalks(); v = await look('else');
  check('several at once: in the order in which they were handed in; a link and a folder stay where they are, and the page goes on', v.parts.slice(7).map((p) => p.seconds).join() === four.join() && box().filter((f) => f.startsWith('added-')).join() === 'added-000000000001.m4a,added-000000000002.m4a' && readdirSync(dir('else', '.incoming')).every((f) => !f.startsWith('added-')), [v.parts?.map((p) => p.seconds), box()]);
  renameSync(dir('else', 'inbox'), dir('else', 'elsewhere')); symlinkSync(dir('else', 'elsewhere'), dir('else', 'inbox'));
  check('…the inbox is a link itself: the page goes on, and the files are made', (await look('else')).parts?.length === 11 && execFileSync(python_(), [path.resolve('studio/tools/voices/talk.py'), 'write', '--talk', 'else'], { encoding: 'utf8' }) === '');
  rmSync(dir('else', 'inbox')); renameSync(dir('else', 'elsewhere'), dir('else', 'inbox')); rmSync(dir('else', 'inbox/added-000000000001.m4a')); rmSync(dir('else', 'inbox/added-000000000002.m4a'), { recursive: true });
  const said = add('two.m4a'); await lookAfterTalks();
  const note = /inbox\/added-[0-9a-f]{12}\.txt/.exec(said)?.[0] ?? 'none';
  check('…one that is refused: why stands where the tool said', (await look('else')).parts.length === 11 && existsSync(dir('else', note)) && readFileSync(dir('else', note), 'utf8').includes('not as Editable'), [said, box()]);
  check('…the tool itself refuses another kind, and what is not there', /^no: .*m4a, webm, mp3, wav work/.test(add('a.aiff')) && /^no: there is no file/.test(add('nothing.m4a')));

  // ---- in the page's words
  const { unwrittenWords, wordsState } = await import('../src/components/talk/words');
  check('a voice without words: where, and what to do', unwrittenWords({ at: 0.4, to: 76 }) === 'From 0:00 to 1:16 your Mac heard a voice but wrote no words. Listen, and say it again if it matters.' && wordsState({ state: 'nothing', unwritten: [{ at: 0, to: 9 }] }) === '');
  check('how far a part is', wordsState({ state: 'writing', percent: 40 }) === 'Your Mac is writing it down: 40 %' && wordsState({ state: 'nothing' }) === 'No words were heard in it.' && wordsState({ state: 'failed', why: 'It took too long.' }) === 'Not written down yet. It took too long. The recording is safe.' && !wordsState({ state: 'written' }) && !wordsState({ state: 'kept' }));

  await writtenDown();
  console.log(`\n${checks} checks passed`);

  // ---- written down (#248), by the studio's own talk.py; only uv, which would start Whisper, is stood in
  async function writtenDown(): Promise<void> {
    const G = globalThis as Record<string, unknown>;
    /** As an app that has just begun: it remembers nothing of what it had begun. */
    const restart = () => { for (const s of Object.values(G.__hhTalkWords2 as object) as Map<string, string>[]) s.clear(); Object.assign(G.__hhRecordQueue as object, { waiting: [], busy: false }); };
    const file = (name: string) => path.join(root, name);
    /** Nobody listens to a recording or makes a transcript any more. To be asked before a file is changed by hand: in the app only talk.py hear
     *  changes the words, and it makes the transcript again itself; one that has read them before this test's hand came would stay. */
    const still = async (): Promise<void> => {
      const { writing, next } = G.__hhTalkWords2 as Record<string, Map<string, unknown>>;
      const queue = G.__hhRecordQueue as { waiting: unknown[]; busy: boolean };
      // three times: one ends, and the next one after it begins a moment later
      for (let i = 0, quiet_ = 0; quiet_ < 3; i++) {
        if (i > 600) throw new Error('somebody still writes');
        const runs = execFileSync('ps', ['-eo', 'args'], { encoding: 'utf8', maxBuffer: 16 << 20 }).includes(`${file('tools/voices/talk.py')} `);
        quiet_ = runs || queue.busy || queue.waiting.length || writing.size || next.size ? 0 : quiet_ + 1;
        await new Promise((done) => setTimeout(done, 25));
      }
    };
    symlinkSync(path.resolve('studio/tools'), file('tools'));
    // what it "hears" is in said.json, by recording; it waits while `hold` is there, and says when it began and ended
    writeFileSync(file('uv'), `#!${pythonBin()}
import json, os, sys, time
a = sys.argv; R = ${JSON.stringify(root)}; at = lambda x: os.path.join(R, x)
def wait():
    while os.path.exists(at('hold')): time.sleep(0.02)
if '-c' in a: open(at('fetched'), 'a').write(a[-1] + chr(10)); wait(); sys.exit(0)
k = next(i for i, x in enumerate(a) if x.endswith('whisper_words.py')); rid = os.path.basename(a[k + 1]).split('.')[0]
S = json.load(open(at('said.json'))).get(rid, {}); open(at('ran'), 'a').write('+' + rid + chr(10))
json.dump(dict(heard=40, of=100), open(a[a.index('--progress') + 1], 'w')); wait()
open(at('ran'), 'a').write('-' + rid + chr(10))
if S.get('fails'): sys.exit(S['fails'])
json.dump([dict(text=t, start=i * 0.5, end=i * 0.5 + 0.4, type='word', probability=0.9) for i, t in enumerate(S.get('text', 'My secret spoon.').split())], open(a[k + 2], 'w'))
`, { mode: 0o755 });
    const models = (name: string) => { const d = file(`hub/models--${name}/snapshots/x`); mkdirSync(d, { recursive: true }); writeFileSync(path.join(d, 'model.bin'), ''); };
    models('Systran--faster-whisper-small.en');
    Object.assign(process.env, { HARNESS_UV: file('uv'), HF_HUB_CACHE: file('hub'), HARNESS_APP: root });
    const says = (x: object) => writeFileSync(file('said.json'), JSON.stringify(x));
    const hold = (on: boolean) => (on ? writeFileSync(file('hold'), '') : rmSync(file('hold'), { force: true }));
    const ran = () => (existsSync(file('ran')) ? readFileSync(file('ran'), 'utf8').trim().split('\n') : []);
    const logged: string[] = [];
    const hearing = (id: string) => dir('told', `recordings/${id}.hearing.json`);
    const until = async (what: string, ok: (v: TalkView) => boolean, slug = 'told'): Promise<TalkView> => { let v = await look(slug); for (let i = 0; i < 400 && !ok(v); i++) { await new Promise((done) => setTimeout(done, 50)); v = await look(slug); } check(what, ok(v), [v.parts?.map((p) => [p.id, p.state, p.percent, p.why]), logged, ran(), v.parts?.filter((p) => p.state === 'failed' && existsSync(hearing(p.id))).map((p) => readFileSync(hearing(p.id), 'utf8').trim())]); return v; };
    const states = (v: TalkView) => v.parts.map((p) => p.state).join();
    const transcript = () => JSON.parse(readFileSync(dir('told', 'transcript.json'), 'utf8')) as { done: boolean; complete: boolean; rev: number; parts: { recording: string; state: string; text: { at: number; text: string }[] }[]; left_out: { recording: string }[] };
    const say = { log: console.log, error: console.error, warn: console.warn };
    for (const k of ['error', 'warn'] as const) console[k] = (...x: unknown[]) => { logged.push(x.map(String).join(' ')); };
    // the parts of the talks above would have their turn, too
    const talk = readFileSync(dir('spoon', 'talk.json')); rmSync(talks, { recursive: true });
    mkdirSync(dir('told'), { recursive: true }); writeFileSync(dir('told', 'talk.json'), talk);

    says({ 'P01-1': { text: 'Where did my secret spoon go?' } }); hold(true);
    e = await record('told', 'told-0001', six);
    check('a part that has come: its turn comes by itself', ['waits', 'writing'].includes(e.body.parts[0].state), e.body.parts[0]);
    await record('told', 'told-0002', six);
    let v = await until('…how far it is; the next one waits', (x) => states(x) === 'writing,waits' && x.parts[0].percent === 40);
    await start('told', 'told-0099');
    const [while_, ms] = await timed(async () => [await piece('told', 'told-0099', 0, ten), await piece('told', 'told-0099', ten.length, ten), await post('told', 'out', { part: 'P02', out: false, rev: 0 }), await look('told')]);
    check('…and nobody waits for Whisper: a piece, a press and a look are answered at once', ms < 5000 && (while_[1] as Got<{ have: number }>).body.have === 2 * ten.length && ran().join() === '+P01-1', ms);
    rmSync(dir('told', '.incoming'), { recursive: true });
    // ---- the app is stopped, and started again
    const pid = (JSON.parse(readFileSync(hearing('P01-1'), 'utf8')) as { pid: number }).pid;
    restart();
    await lookAfterTalks();
    v = await look('told');
    await new Promise((done) => setTimeout(done, 300));
    check('the app started again: the run goes on, found by its number, and no other begins beside it', v.parts[0].state === 'writing' && v.parts[1].state === 'waits' && ran().join() === '+P01-1' && (JSON.parse(readFileSync(hearing('P01-1'), 'utf8')) as { pid: number }).pid === pid, ran());
    hold(false);
    v = await until('…both written down, once each and one after the other', (x) => states(x) === 'written,written');
    check('…with their words', v.parts[0].text?.[0].text === 'Where did my secret spoon go?' && ran().join() === '+P01-1,-P01-1,+P02-1,-P02-1', ran());
    check('…and the director\'s files', readFileSync(dir('told', 'transcript.md'), 'utf8').includes('[0:00] Where did my secret spoon go?') && transcript().parts.length === 2 && !transcript().complete);
    // ---- a link in the place of what the tool wrote
    await still();
    rmSync(dir('told', 'transcript.json')); symlinkSync(path.join(out, 'secret.txt'), dir('told', 'transcript.json'));
    const seen = outside();
    check('a transcript that is a link: not read, not written through', !JSON.stringify(await look('told')).includes('a secret') && outside() === seen);
    await still();
    rmSync(dir('told', 'transcript.json'), { force: true }); restart();
    await until('…without it, all is there again', (x) => states(x) === 'written,written');
    // ---- it dies
    hold(true); await record('told', 'told-0003', six);
    await until('a third one runs', (x) => x.parts[2].state === 'writing' && x.parts[2].percent === 40);
    process.kill(-(JSON.parse(readFileSync(hearing('P03-1'), 'utf8')) as { pid: number }).pid, 'SIGKILL'); hold(false);
    v = await until('killed halfway: written from its beginning, and not "being written" for ever', (x) => x.parts[2].state === 'written');
    check('…and the log does not send anybody to a reason that is not there', logged.some((l) => l.includes('P03-1') && l.includes('was not written down')) && !logged.some((l) => l.includes('P03-1') && l.includes('has why')), logged);
    check('…it began twice', ran().filter((x) => x === '+P03-1').length === 2, ran());
    await still();
    rmSync(dir('told', 'recordings/P03-1.stt.json')); rmSync(dir('told', 'transcript.json'));
    const dead = { language: 'en', pid: 999_999, since: new Date().toISOString(), until: new Date(Date.now() + 60_000).toISOString(), percent: 10 };
    writeFileSync(hearing('P03-1'), JSON.stringify({ ...dead, tries: 3 }));
    v = await until('one that dies each time: not for ever; said, with Try again', (x) => x.parts[2].state === 'failed' && x.parts[2].why === 'It stopped 3 times before it was through.');
    await until('…and the director reads why, too', () => readFileSync(dir('told', 'transcript.md'), 'utf8').includes('Not written down yet. It stopped 3 times before it was through.'));
    check('…an older page can\'t press it', (await post('told', 'again', { part: 'P03', rev: v.rev + 1 })).body.stale === true && (await post('told', 'again', { part: 'P09', rev: v.rev })).status === 404);
    // a Mac with much to do: the tool is started, and it takes a while before it says anything itself
    const quick = process.env.HARNESS_PYTHON;
    writeFileSync(file('late'), ''); writeFileSync(file('late-python'), `#!/bin/sh\ncase "$*" in *" hear "*) touch "${file('late-is')}"; while [ -e "${file('late')}" ]; do sleep 0.02; done;; esac\nexec "${quick ?? 'python3'}" "$@"\n`, { mode: 0o755 });
    process.env.HARNESS_PYTHON = file('late-python');
    e = await post('told', 'again', { part: 'P03', rev: v.rev });
    check('…Try again: it waits its turn', ['waits', 'writing'].includes(e.body.parts[2].state) && e.body.rev === v.rev + 1, e.body.parts[2]);
    for (let i = 0; i < 400 && !existsSync(file('late-is')); i++) await new Promise((done) => setTimeout(done, 25));
    v = await look('told');
    check('…and still, once the tool is started and has not said a word: the page goes on looking', existsSync(file('late-is')) && v.parts[2].state === 'waits', v.parts[2]);
    rmSync(file('late')); if (quick) process.env.HARNESS_PYTHON = quick; else delete process.env.HARNESS_PYTHON;
    await until('…and is there', (x) => x.parts[2].state === 'written');
    // a process of that number that is not ours, and one that should have stopped itself long ago
    for (const [what, h] of [['from before the Mac was started', { since: '2020-01-01T00:00:00.000Z' }], ['far over its time', { until: new Date(Date.now() - 120_000).toISOString() }]] as [string, object][]) {
      await still();
      rmSync(dir('told', 'recordings/P03-1.stt.json')); rmSync(dir('told', 'transcript.json')); writeFileSync(hearing('P03-1'), JSON.stringify({ ...dead, pid: process.pid, tries: 1, ...h }));
      await until(`a run ${what} is none`, (x) => x.parts[2].state === 'written');
    }
    // ---- it does not work
    says({ 'P04-1': { fails: 'uv: no space left' } });
    await record('told', 'told-0004', six);
    v = await until('Whisper does not run: said, and the recording is safe', (x) => x.parts[3].state === 'failed' && x.parts[3].why === 'Whisper did not run on your Mac.');
    const times = ran().filter((x) => x === '+P04-1').length;
    await still();
    restart(); await lookAfterTalks(); await look('told'); await new Promise((done) => setTimeout(done, 300));
    await still();
    check('…no look tries it again by itself, also after a restart', times === 1 && ran().filter((x) => x === '+P04-1').length === 1 && (await look('told')).parts[3].state === 'failed');
    says({});
    // the run that failed has not let go of the part yet, as one does that an app before this one began
    const holds = spawn(process.env.HARNESS_PYTHON ?? 'python3', ['-c', 'import fcntl, sys; f = open(sys.argv[1], "r+b"); fcntl.flock(f, fcntl.LOCK_EX); print("held", flush=True); sys.stdin.read()', hearing('P04-1')], { stdio: ['pipe', 'pipe', 'inherit'] });
    await new Promise((done) => holds.stdout.once('data', done));
    await post('told', 'again', { part: 'P04', rev: v.rev }); await still();
    v = await look('told');
    check('Try again, while the run before is just ending: it still has its turn coming', v.parts[3].state === 'waits', v.parts[3]);
    holds.stdin.end(); await new Promise((done) => holds.once('exit', done));
    await until('…Try again does', (x) => x.parts[3].state === 'written');
    // ---- another language, left out, done
    v = await look('told'); hold(true);
    await post('told', 'language', { part: 'P04', language: 'bg', rev: v.rev });
    v = await until('in another language: written once more, and its model comes first, which is said', (x) => x.parts[3].state === 'writing' && x.parts[3].why === 'A model of 1.6 GB comes to your Mac first, this once.');
    await post('told', 'out', { part: 'P04', out: true, rev: v.rev }); hold(false);
    v = await until('…it is there, though left out meanwhile', (x) => x.parts[3].state === 'written' && x.parts[3].language === 'bg');
    says({ 'P05-1': { text: '' } });
    await record('told', 'told-0005', six);
    v = await until('nothing said in it: said so', (x) => x.parts[4].state === 'nothing' && x.parts[4].text === undefined);
    e = await post('told', 'done', { rev: v.rev });
    check('done, and all of it written: complete', e.body.done && e.body.complete && (await got<TalkList>(scoped(() => list.GET()))).body.talks.find((t) => t.slug === 'told')?.state === 'complete', e.body);
    await until('…the files say so, too', () => transcript().complete && transcript().done && transcript().parts.length === 4 && transcript().left_out[0].recording === 'P04-1' && transcript().rev === e.body.rev);
    // a transcript is being made, and has read all there is
    const python = process.env.HARNESS_PYTHON;
    writeFileSync(file('slow'), ''); writeFileSync(file('slow-python'), `#!/bin/sh\n"${python ?? 'python3'}" "$@"; r=$?\ntouch "${file('slow-is')}"; while [ -e "${file('slow')}" ]; do sleep 0.02; done; exit $r\n`, { mode: 0o755 });
    process.env.HARNESS_PYTHON = file('slow-python');
    await post('told', 'out', { part: 'P04', out: true, rev: e.body.rev });
    for (let i = 0; i < 400 && !existsSync(file('slow-is')); i++) await new Promise((done) => setTimeout(done, 50));
    const wasComplete = transcript().complete;
    await start('told', 'told-0010'); rmSync(file('slow'));
    for (let i = 0; i < 200 && transcript().complete; i++) await new Promise((done) => setTimeout(done, 50));      // nobody looks
    check('one more part begins, also while the files are made: they say at once that it is not all there', wasComplete && !transcript().complete, [wasComplete, logged.slice(-2)]);
    if (python) process.env.HARNESS_PYTHON = python; else delete process.env.HARNESS_PYTHON;
    await piece('told', 'told-0010', 0, six); quiet('told', 'told-0010'); rmSync(dir('told', '.incoming'), { recursive: true });
    hold(true); await record('told', 'told-0006', ten, { part: 'P01' });
    v = await until('a part recorded again: its old words are gone at once', (x) => x.parts[0].id === 'P01-2' && x.parts[0].state === 'writing' && x.parts[0].text === undefined && !x.complete);
    await post('told', 'use', { part: 'P01', id: 'P01-1', rev: v.rev }); hold(false);
    const before = ran().filter((x) => x === '+P01-1').length;
    await until('…the earlier one counts again: its words are still there', (x) => x.parts[0].id === 'P01-1' && x.parts[0].text?.[0].text === 'Where did my secret spoon go?');
    check('…nobody listened to it twice', ran().filter((x) => x === '+P01-1').length === before);
    // ---- a word put right (#252)
    mkdirSync(dir('mend')); copyFileSync(dir('told', 'talk.json'), dir('mend', 'talk.json'));
    says({ 'P01-1': { text: 'Then jimmey said, link bays! Ask Jimmey. Jimmey?' }, 'P02-1': { text: 'So Jimmey went.' }, 'P01-2': { text: 'Then jimmey said it anew.' } });
    await record('mend', 'mend-0001', six); await record('mend', 'mend-0002', six);
    const both_ = (x: TalkView) => states(x) === 'written,written';
    v = await until('two parts with a name that is wrong in both', both_, 'mend');
    const words = (x: TalkView, i = 0) => x.parts[i].text!.flatMap((q) => q.words!);
    check('the view has each word with its place', words(v).map((w) => `${w.n}${w.to > w.n ? `-${w.to}` : ''} ${w.text}`).join('|') === '0 Then|1 jimmey|2 said,|3 link|4 bays!|5 Ask|6 Jimmey.|7 Jimmey?', words(v));
    const raw = ['P01-1', 'P02-1'].map((id) => readFileSync(dir('mend', `recordings/${id}.stt.json`), 'utf8'));
    const change = (part: string, from: number, to: number, text?: string) => ({ part, id: `${part}-1`, from, to, ...(text === undefined ? {} : { text }) });
    const mend = (rev: number, ...changes: object[]) => post('mend', 'mend', { changes, rev });
    e = await mend(0, change('P01', 3, 4, 'SpoonBox!'));
    check('two words become one: in the answer already, and the words after it keep their places', e.status === 200 && e.body.rev === 1 && words(e.body).slice(3, 5).map((w) => [w.n, w.to, w.text, w.heard].join()).join('|') === '3,4,SpoonBox!,link bays!|5,5,Ask,' && e.body.parts[0].text![0].text.startsWith('Then jimmey said, SpoonBox! Ask'), words(e.body));
    e = await mend(1, change('P01', 1, 1, 'lil jimmy jim-jam'), change('P01', 6, 6, 'Jimmy.'), change('P01', 7, 7, 'Jimmy?'), change('P02', 1, 1, 'Jimmy'));
    const files_ = () => ['transcript.md', 'transcript.json'].map((f) => readFileSync(dir('mend', f), 'utf8'));
    check('one becomes more, and a name in every part with one press: in both files when the answer comes', e.status === 200 && words(e.body)[1].text === 'lil jimmy jim-jam' && files_()[0].includes('Then lil jimmy jim-jam said, SpoonBox! Ask Jimmy. Jimmy?') && files_()[0].includes('So Jimmy went.') && files_()[1].includes('"heard": "Jimmey."'), files_()[0]);
    check('…with the time it had', (JSON.parse(files_()[1]) as { parts: { words: { n: number; start: number; end: number }[] }[] }).parts[1].words.map((w) => [w.n, w.start, w.end].join()).join('|') === '0,0,0.4|1,0.5,0.9|2,1,1.4');
    e = await mend(2, change('P01', 6, 6), change('P01', 7, 7), change('P02', 1, 1));
    check('taken back with one press: as it was heard', words(e.body).slice(-2).map((w) => w.text + String(w.heard)).join() === 'Jimmey.undefined,Jimmey?undefined' && files_()[0].includes('So Jimmey went.') && words(e.body)[1].text === 'lil jimmy jim-jam', words(e.body));
    e = await mend(3, change('P01', 2, 3, 'said "Spoon'));
    check('a new one over a part of an old one: the old one is gone, whole', words(e.body).map((w) => w.text).join(' ') === 'Then lil jimmy jim-jam said "Spoon bays! Ask Jimmey. Jimmey?', words(e.body));
    check('Whisper\'s words and the recordings are as they were', ['P01-1', 'P02-1'].every((id, i) => readFileSync(dir('mend', `recordings/${id}.stt.json`), 'utf8') === raw[i] && readFileSync(dir('mend', `recordings/${id}.m4a`)).equals(six)));
    const kept_ = readFileSync(dir('mend', 'page.json'), 'utf8');
    for (const [what, x, status] of [['an older page', mend(3, change('P01', 0, 0, 'x')), 409], ['another recording', mend(4, { ...change('P01', 0, 0, 'x'), id: 'P01-2' }), 409], ['no such part', mend(4, change('P09', 0, 0, 'x')), 404], ['past the end', mend(4, change('P01', 7, 8, 'x')), 400], ['the wrong way round', mend(4, change('P01', 3, 2, 'x')), 400], ['no place', mend(4, change('P01', -1, 0, 'x')), 400],
      ['81 letters', mend(4, change('P01', 0, 0, 'x'.repeat(81))), 400], ['no letter', mend(4, change('P01', 0, 0, ' … ')), 400], ['a number', mend(4, { ...change('P01', 0, 0), text: 7 }), 400], ['nothing', mend(4), 400], ['501 places', mend(4, ...Array.from({ length: 501 }, () => change('P01', 0, 0, 'x'))), 400], ['one good and one bad', mend(4, change('P01', 0, 0, 'x'), change('P01', 9, 9, 'x')), 400]] as [string, Promise<Got<TalkView>>, number][])
      check(`refused: ${what}`, (await x).status === status && readFileSync(dir('mend', 'page.json'), 'utf8') === kept_, (await x).status);
    e = await mend(4, change('P01', 0, 0, 'Zoë\u202e <b>\n\t小明</b>\u0000'));
    check('odd letters: one line, nothing that nobody sees, and no more than text', words(e.body)[0].text === 'Zoë <b> 小明</b>', words(e.body)[0]);
    e = await mend(5, change('P01', 5, 5, 'Ask'));
    check('a word that is right: said so', words(e.body).find((w) => w.n === 5)?.heard === 'Ask');
    await mend(6, change('P02', 1, 1, 'Jimmy'));
    const five = await Promise.all([1, 2, 3, 4, 5].map(async () => (await mend(7, change('P02', 0, 0, 'And'))).status));
    check('pressed five times at once: once', five.filter((x) => x === 200).length === 1 && five.filter((x) => x === 409).length === 4, five);
    await until('…and both files have it', () => files_()[0].includes('And Jimmy went.') && files_()[1].includes('"rev": 8'), 'mend');
    await still();
    rmSync(dir('mend', 'transcript.json')); mkdirSync(dir('mend', 'transcript.json'));
    const later_ = await mend(8, change('P02', 0, 0, 'Then'));
    check('the text can\'t be written just now: said, and what was put right is safe', later_.status === 409 && later_.body.saved === true && later_.body.error?.startsWith('It is saved.') === true && later_.body.stale === undefined && readFileSync(dir('mend', 'page.json'), 'utf8').includes('"text": "Then"'), later_);
    v = await look('mend');
    check('…the page knows that it is to look again, and its next press is no other tab\'s', v.behind === true && v.rev === 9, [v.behind, v.rev]);
    await still();
    rmSync(dir('mend', 'transcript.json'), { recursive: true }); restart();
    await until('…and it comes by itself', (x) => both_(x) && words(x, 1)[0]?.text === 'Then' && x.behind === undefined, 'mend');
    // P01 is written down again, with two words more in front, half a second in all: the mends go with their words
    const [stt_, had_] = [dir('mend', 'recordings/P01-1.stt.json'), readFileSync(dir('mend', 'recordings/P01-1.stt.json'), 'utf8')];
    const heard_ = JSON.parse(had_) as { words: { text: string; start: number; end: number }[]; times: number[][] };
    const [move, few] = [([a, b]: number[]) => [a + 0.3, b + 0.3], [[0, 0.1], [0.1, 0.2]]];
    await still();
    writeFileSync(stt_, JSON.stringify({ ...heard_, words: [...few.map(([start, end]) => ({ type: 'word', text: 'Well', start, end, probability: 0.9 })), ...heard_.words.map((w) => ({ ...w, start: w.start + 0.3, end: w.end + 0.3 }))], times: [...few, ...heard_.times.map(move)] }));
    const saidIn = (x: TalkView, i = 0) => words(x, i).map((w) => w.text).join(' ');
    e = await mend(9, change('P01', 9, 9, 'Jimmy?'));
    check('written down again: one more mend, and those before it went with their words', e.status === 200 && saidIn(e.body) === 'Well Well Zoë <b> 小明</b> lil jimmy jim-jam said "Spoon bays! Ask Jimmey. Jimmy?', saidIn(e.body));
    await still();
    writeFileSync(stt_, JSON.stringify({ ...heard_, words: heard_.words.map((w, i) => (i === 1 ? { ...w, text: 'Jimena' } : w)) }));
    e = await mend(10, change('P01', 5, 5, 'Ask'));
    check('another word there now: it stays as it is heard, and the director reads what was put right', saidIn(e.body).startsWith('Zoë <b> 小明</b> Jimena said "Spoon') && files_()[0].includes('(the owner put “jimmey” right here: “lil jimmy jim-jam”.'), files_()[0]);
    await still();
    writeFileSync(stt_, had_);
    e = await mend(11, change('P01', 7, 7));
    check('…it is not lost: the word is there again, and so is the mend', saidIn(e.body).includes('lil jimmy jim-jam said') && !files_()[0].includes('(the owner put'), saidIn(e.body));
    v = await look('mend');
    await post('mend', 'language', { part: 'P02', language: 'en', rev: v.rev });
    check('the language it had: nothing is lost', readFileSync(dir('mend', 'page.json'), 'utf8').includes('"text": "Then"'));
    await post('mend', 'language', { part: 'P02', language: 'bg', rev: v.rev + 1 });
    v = await until('another language: other words, and no mends for them', (x) => both_(x) && x.parts[1].language === 'bg' && words(x, 1)[0]?.text === 'So', 'mend');
    await record('mend', 'mend-0003', six, { part: 'P01' });
    v = await until('a part recorded again starts with none', (x) => both_(x) && x.parts[0].id === 'P01-2' && words(x)[1].text === 'jimmey', 'mend');
    e = await post('mend', 'use', { part: 'P01', id: 'P01-1', rev: v.rev });
    await until('…and the one before has its own still', (x) => both_(x) && words(x)[1]?.text === 'lil jimmy jim-jam', 'mend');
    check('nothing that was put right is in the log', !/jimm|SpoonBox|小明/i.test([...logged, readFileSync(path.join(root, 'harness', 'writes.log'), 'utf8')].join('\n')));

    // ---- a voice where no words were written (test_talk.py has how that is told)
    const heard1 = dir('mend', 'recordings/P01-1.stt.json');
    await still();
    writeFileSync(heard1, JSON.stringify({ ...(JSON.parse(readFileSync(heard1, 'utf8')) as object), without_words: [[4.5, 5.8]] })); rmSync(dir('mend', 'transcript.json'));
    v = await until('it is named: on the page', (x) => both_(x) && JSON.stringify(x.parts[0].unwritten) === '[{"at":4.5,"to":5.8}]' && x.parts[1].unwritten === undefined, 'mend');
    check('…and for the director, at its place', /\n\[0:04-0:05\] \(a voice, and no words were written down/.test(files_()[0]), files_()[0]);

    await still();
    rmSync(file('tools')); mkdirSync(file('tools/voices'), { recursive: true }); writeFileSync(file('tools/voices/talk.py'), `import runpy, sys\nif 'hear' in sys.argv: sys.exit('no numpy here')\nrunpy.run_path(${JSON.stringify(path.resolve('studio/tools/voices/talk.py'))}, run_name='__main__')\n`);
    await record('told', 'told-0007', six);
    await until('the tool itself does not start: said once, and not tried at every look', (x) => x.parts[5].state === 'failed' && x.parts[5].why === 'Your Mac could not begin to write it down.');
    await until('…and the director reads it', () => readFileSync(dir('told', 'transcript.md'), 'utf8').includes('Your Mac could not begin to write it down.'));
    await still();
    Object.assign(console, say);
    const all_ = [...logged, readFileSync(path.join(root, 'harness', 'writes.log'), 'utf8')].join('\n');
    check('nothing that was said is in a log', logged.length > 0 && !/secret|spoon go|My /.test(all_), all_.split('\n').filter((l) => /secret|spoon go/.test(l)));
  }
}

// it may have stopped in the middle, with a transcript on its way into the folder; and the console may be the test's own then
const GONE = { recursive: true, force: true, maxRetries: 20, retryDelay: 200 };
main().then(() => { rmSync(root, GONE); process.exit(0); }, (e: unknown) => { rmSync(root, GONE); process.stderr.write(`${(e as Error)?.stack ?? String(e)}\n`); process.exit(1); });
