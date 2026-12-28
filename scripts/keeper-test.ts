// npx tsx scripts/keeper-test.ts [unit|web|built|all]   (docs/keeper.md; run from the harness folder)
// Alma's keeper with the real AlmaSession code and a stand-in for the claude CLI (scripts/fixtures/fake-claude.mjs).
// Everything lives in its own data folder under .keeper-test/ (deleted after unless KEEP=1): its own harness folder,
// socket, alma-procs.json, film repo and account folders, so nothing can reach a harness you are running, its keeper or
// its Almas; its web servers listen on 127.0.0.1:8991 and 8992 (KEEPER_TEST_PORTS=<dev>,<built> for others). Every
// process it starts (keepers, stand-ins, web servers) is recorded and, at the end, checked with ps -p and stopped by
// its exact pid.
//   unit   1 a turn through the keeper equals the in-process one · 3 a send's key makes it once (only for the same
//          film and words), a keeper that does not answer refuses it in words · 4 two clients on one data folder: one
//          keeper, one Alma per film · 5 idle close and resume, interrupt, the early account switch, the limit
//          fallback · 2c the web side's client gone mid-turn and back · 6 the keeper killed mid-turn · 7 going back
//          with keeper-ctl · 9 restart when idle never cuts a turn (the CLI's own turn after a sub-agent's end) nor
//          refuses a message (one sent while it closes calls the closing off), and closing idle Almas is quick · memory
//   web    2 the web app (next dev) stopped mid-turn and started again, the reply's notice once · 2b Next's own restart
//          of its server child mid-turn · 2d the keeper killed, a message sent at once · 3 a key sent twice through
//          the route, a message sent while the keeper restarts
//   built  8 next build && next start with the keeper: a turn, and the memory of web and keeper
import { execFileSync, spawn, type ChildProcess } from 'node:child_process';
import { existsSync, mkdirSync, openSync, readFileSync, rmSync, utimesSync, writeFileSync } from 'node:fs';
import net from 'node:net';
import path from 'node:path';
import type { ThreadEvent } from '../src/server/types';

const WT = process.cwd();
const [DEV_PORT, BUILT_PORT] = (process.env.KEEPER_TEST_PORTS || '8991,8992').split(',').map(Number);
if (!existsSync(path.join(WT, 'src/server/keeper/main.ts'))) { console.log('run from the harness folder'); process.exit(2); }
// KEEPER_TEST_DIR: another base folder for the run (a short one under /tmp); the run's folder is made inside it
const root = path.join(process.env.KEEPER_TEST_DIR || path.join(WT, '.keeper-test'), `run-${Date.now().toString(36)}`);
const fake = path.join(WT, 'scripts', 'fixtures', 'fake-claude.mjs');
const fakeLog = path.join(root, 'fake.log');
const repo = path.join(root, 'repo');
mkdirSync(repo, { recursive: true });
writeFileSync(path.join(repo, 'films.txt'), '');
for (const d of ['acct0', 'acct1', 'acct2', 'finalcuts', 'library']) mkdirSync(path.join(root, d), { recursive: true });

// the environment every part shares: nothing points at a real folder, account or key
for (const k of ['HARNESS_ALMA_DRYRUN', 'HARNESS_ALMA_ADD_DIRS', 'ANTHROPIC_API_KEY', 'ANTHROPIC_AUTH_TOKEN', 'HARNESS_CLAUDE_ACCOUNTS', 'HARNESS_RESERVE_API_KEY', 'MOCK', 'HARNESS_KEEPER', 'CLAUDECODE']) delete process.env[k];
for (const k of Object.keys(process.env)) if (k.startsWith('CLAUDE_CODE_')) delete process.env[k];
Object.assign(process.env, {
  HARNESS_FILM_REPO: repo, HARNESS_CLAUDE_BIN: fake, CLAUDE_CONFIG_DIR: path.join(root, 'acct0'), FAKE_LOG: fakeLog,
  HARNESS_OTHER_REPOS: '', HARNESS_FINAL_CUTS: path.join(root, 'finalcuts'), HARNESS_LIBRARY: path.join(root, 'library'),
  HARNESS_DRIVE_ROOT: path.join(root, 'no-drive'), HARNESS_ALMA_STOP_WAIT_MS: '1500', PYTHONDONTWRITEBYTECODE: '1',
});

let checks = 0;
let failed = 0;
function check(what: string, ok: boolean, got?: unknown): boolean {
  checks++;
  if (!ok) { failed++; console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got).slice(0, 900)}`}`); }
  else console.log(`ok · ${what}`);
  return ok;
}
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
async function until(ok: () => boolean | Promise<boolean>, ms = 15000, every = 50): Promise<boolean> {
  const t0 = Date.now();
  while (Date.now() - t0 < ms) { if (await ok()) return true; await sleep(every); }
  return ok();
}

// ---- processes: every pid started here, checked by command line before it is stopped

const started = new Map<number, string>(); // pid → what must be on its command line
function ps(pid: number): string | null {
  try { return execFileSync('/bin/ps', ['-ww', '-o', 'command=', '-p', String(pid)], { encoding: 'utf8' }).trim() || null; } catch { return null; }
}
function rssMb(pid: number): number {
  try { return Math.round(Number(execFileSync('/bin/ps', ['-o', 'rss=', '-p', String(pid)], { encoding: 'utf8' }).trim()) / 1024); } catch { return 0; }
}
const alive = (pid: number) => ps(pid) !== null;
/** The children of `pid` (exact ppid), with their command lines. */
function childrenOf(pid: number): { pid: number; command: string }[] {
  const out = execFileSync('/bin/ps', ['-A', '-ww', '-o', 'pid=,ppid=,command='], { encoding: 'utf8' });
  return out.split('\n').map((l) => /^\s*(\d+)\s+(\d+)\s+(.*)$/.exec(l)).filter((m): m is RegExpExecArray => !!m && Number(m[2]) === pid).map((m) => ({ pid: Number(m[1]), command: m[3] }));
}
function track(pid: number | undefined, mustHave: string): void {
  if (pid) started.set(pid, mustHave);
}
/** Stops one exact pid, only if its command line still has what it had when it was started here. */
function stopExact(pid: number, sig: NodeJS.Signals = 'SIGTERM'): boolean {
  const want = started.get(pid);
  const cmd = ps(pid);
  if (!want || !cmd || !cmd.includes(want)) return false;
  try { process.kill(pid, sig); return true; } catch { return false; }
}
const fakeRecs = (): { pid: number; kind: string; text?: string; resume?: string | null; configDir?: string; subtype?: string; at: number }[] =>
  existsSync(fakeLog) ? readFileSync(fakeLog, 'utf8').trim().split('\n').filter(Boolean).map((l) => JSON.parse(l)) : [];
/** Every stand-in this run started is tracked (they are started by the keepers, not here). */
function trackFakes(): void {
  for (const r of fakeRecs()) if (r.kind === 'start') track(r.pid, fake);
}
function keeperCmd(dir: string): string { return `hitchcock-harness-keeper ${dir}`; }

// ---- a keeper scenario: its own harness folder and client

type Mods = typeof import('../src/server/keeper/client');
let K: Mods;
async function scenario(name: string, env: Record<string, string> = {}) {
  const dir = path.join(root, `h-${name}`);
  process.env.HARNESS_DIR = dir;
  process.env.HARNESS_KEEPER_LOG = path.join(root, `keeper-${name}.log`);
  for (const k of ['HARNESS_CLAUDE_ACCOUNTS', 'HARNESS_ALMA_IDLE_MS', 'HARNESS_ACCOUNT_RESUME_MARGIN_MS', 'HARNESS_KEEPER_RESTART_QUIET_MS']) delete process.env[k];
  Object.assign(process.env, env);
  const client = new K.KeeperClient();
  return { dir, client, keeperPid: async () => { await client.connect(); track(client.keeperPid, keeperCmd(dir)); return client.keeperPid!; } };
}
/** What a turn shows, without the ids and times a run makes up. */
function shape(evs: ThreadEvent[]): string[] {
  return evs.map((e) => {
    switch (e.kind) {
      case 'user': return `user:${e.text}`;
      case 'assistant_text': return `text${e.partial ? '~' : ''}:${e.text}`;
      case 'tool_use': return `tool:${e.name}:${e.summary}`;
      case 'tool_result': return `result-of:${e.summary}:${e.ok}`;
      case 'task': return `task:${e.task.title}:${e.task.state}:${e.task.liveLine ?? ''}:${e.task.steps.length}`;
      case 'result': return `result:${e.ok}:${e.costUsd ?? ''}`;
      case 'system': case 'error': return `${e.kind}:${e.text}`;
      default: return e.kind;
    }
  });
}
const results = (evs: ThreadEvent[]) => evs.filter((e) => e.kind === 'result').length;

// ------------------------------------------------------------------------------------------------------------- unit

async function unit(): Promise<void> {
  K = await import('../src/server/keeper/client');
  const text = '#steps:3:60 #agent:1500 compare the two ways';

  // 1 — in process, then through the keeper, the same stand-in script
  process.env.HARNESS_DIR = path.join(root, 'h-inproc');
  const proc = await import('../src/server/claude/process');
  const a = proc.getAlma('cmp');
  const inproc: ThreadEvent[] = [];
  a.subscribe((e) => inproc.push(e));
  await a.send(text);
  await until(() => results(inproc) >= 2, 20000);
  trackFakes();
  await a.close(10000);

  const s1 = await scenario('one');
  const m = s1.client.mirror('cmp');
  await m.currentSessionId();
  const kpid = await s1.keeperPid();
  check('1 · a keeper was started, detached, in its own session (pgid = pid, not ours)', alive(kpid) && execFileSync('/bin/ps', ['-o', 'pgid=', '-p', String(kpid)], { encoding: 'utf8' }).trim() === String(kpid));
  const viaKeeper: ThreadEvent[] = [];
  m.subscribe((e) => viaKeeper.push(e));
  await m.send(text);
  await until(() => results(viaKeeper) >= 2, 20000);
  trackFakes();
  check('1 · the turn ran to its end through the keeper (its own result and the sub-agent\'s turn)', results(viaKeeper) === 2, shape(viaKeeper));
  const A1 = shape(inproc);
  const B1 = shape(viaKeeper);
  check('1 · the thread events equal those of the in-process way', JSON.stringify(A1) === JSON.stringify(B1), { inproc: A1.filter((x, i) => x !== B1[i]).slice(0, 5), keeper: B1.filter((x, i) => x !== A1[i]).slice(0, 5) });
  // a second client gets the same buffer with the same numbers
  const other = new K.KeeperClient({ spawn: false });
  const m2 = other.mirror('cmp');
  await m2.currentSessionId();
  check('1 · a second client\'s snapshot is the same buffer, with the same emission numbers', JSON.stringify(m2.liveEvents().map((e) => [m2.seqFor(e), e.id])) === JSON.stringify(m.liveEvents().map((e) => [m.seqFor(e), e.id])) && m2.liveEvents().length > 10);
  check('1 · the socket is mode 600', (parseInt(execFileSync('/usr/bin/stat', ['-f', '%Lp', s1.client.paths.socket], { encoding: 'utf8' }).trim(), 8) & 0o077) === 0);

  // memory: idle, then with three stand-in Almas alive
  const idleMb = rssMb(kpid);
  for (const f of ['mem1', 'mem2', 'mem3']) await s1.client.mirror(f).send(`hello ${f}`);
  await until(() => ['mem1', 'mem2', 'mem3'].every((f) => results(s1.client.mirror(f).liveEvents()) >= 1), 15000);
  trackFakes();
  const st = (await s1.client.call('status')) as { sessions: { film: string; alive: boolean }[] };
  const threeMb = rssMb(kpid);
  check(`memory · keeper resident ${idleMb} MB after its first turn, ${threeMb} MB with three Almas alive (${st.sessions.filter((x) => x.alive).length} alive)`, threeMb > 0 && st.sessions.filter((x) => x.alive).length >= 3);
  memory.keeperIdle = idleMb;
  memory.keeperThree = threeMb;

  // 3 — a send's key makes it once; a keeper that never answers refuses the message
  const before = fakeRecs().filter((r) => r.kind === 'line' && r.text?.includes('only once please')).length;
  const [e1, e2] = await Promise.all([m.send('only once please', undefined, 'k-dup'), m.send('only once please', undefined, 'k-dup')]);
  const e3 = await m.send('only once please', undefined, 'k-dup');
  await sleep(600);
  const lines = fakeRecs().filter((r) => r.kind === 'line' && r.text?.includes('only once please')).length - before;
  check('3 · the same key three times: one message, one event id, one line to the CLI', e1.id === e2.id && e2.id === e3.id && lines === 1, { ids: [e1.id, e2.id, e3.id], lines });
  check('3 · where a message is, asked through the keeper: with her once it went out, unknown for any other', (await m.messageAt(e1.id)) === 'out' && (await m.messageAt('nobody')) === undefined, [await m.messageAt(e1.id)]);
  // one that was dropped was none: its key sends it again, and only then
  await m.send('slow #steps:8:200', undefined, 'k-slow');
  const gone = await m.send('dropped, then sent', undefined, 'k-gone');
  await m.interrupt();
  await until(async () => (await m.messageAt(gone.id)) === 'dropped', 5000);
  const anew = await Promise.all([m.send('dropped, then sent', undefined, 'k-gone'), m.send('dropped, then sent', undefined, 'k-gone')]);
  await until(async () => (await m.messageAt(anew[0].id)) === 'out', 8000);
  const went = fakeRecs().filter((r) => r.kind === 'line' && r.text?.includes('dropped, then sent')).length;
  check('3 · a message dropped on its way: the same key sends it anew, once', anew[0].id !== gone.id && anew[0].id === anew[1].id && went === 1, { gone: gone.id, anew: anew.map((e) => e.id), went });
  // two pages whose keys happen to match: another film, or other words, is another message
  const e4 = await s1.client.mirror('mem1').send('only once please', undefined, 'k-dup');
  const e5 = await m.send('other words, same key', undefined, 'k-dup');
  await sleep(600);
  const lines2 = fakeRecs().filter((r) => r.kind === 'line' && (r.text?.includes('other words, same key') || r.text?.includes('only once please'))).length - before;
  check('3 · the same key for another film or other words is another message (both reach the CLI)', e4.id !== e1.id && e5.id !== e1.id && lines2 === 3, { lines2 });

  // tellNext (a take's count off its plan, server/edit/shots.ts): the keeper's Alma shows the line now and gets the
  // note once, with her next message only
  {
    const line = 'S9 · take 3 landed with 2 shots, its plan has 3';
    const note = 'NOTE-tellnext-7f3: S9 take 3 has 2 shots, the plan 3';
    m.tellNext(line, note);
    m.tellNext(line, note); // told twice before her next message: still one note
    const shown = () => m.liveEvents().filter((e) => e.kind === 'system' && e.text === line).length;
    await until(() => shown() >= 1, 5000);
    const mk = fakeRecs().length;
    await m.send('after the count note');
    await m.send('and one more');
    await until(() => fakeRecs().slice(mk).filter((r) => r.kind === 'line' && r.text?.includes('and one more')).length === 1, 10000);
    const sent = fakeRecs().slice(mk).filter((r) => r.kind === 'line');
    const withNote = sent.filter((r) => r.text?.includes(note));
    check('tellNext · through the keeper: the line in the thread, the note once, on her next message only', shown() >= 1 && withNote.length === 1 && (withNote[0].text?.split(note).length ?? 0) === 2 && !!withNote[0].text?.includes('after the count note'), { shown: shown(), withNote: withNote.length });
  }
  other.close();
  s1.client.close();

  {
    // a socket that someone holds and never answers: no second keeper is started, the message is refused in words
    const dir = path.join(root, 'h-silent');
    mkdirSync(dir, { recursive: true });
    process.env.HARNESS_DIR = dir;
    process.env.HARNESS_KEEPER_WAIT_MS = '3000';
    const c = new K.KeeperClient();
    writeFileSync(c.paths.lockFile, JSON.stringify({ pid: 1, token: 'x' }));
    const silent = net.createServer(() => undefined);
    await new Promise<void>((r) => silent.listen(c.paths.socket, r));
    const t0 = Date.now();
    let err: unknown;
    try { await c.mirror('f').send('hello'); } catch (e) { err = e; }
    check('3 · a keeper that does not answer: KeeperUnavailable within the wait, in the words every caller shows ("…the message was not sent")', err instanceof K.KeeperUnavailable && Date.now() - t0 < 9000 && err.message.startsWith(K.NOT_SENT_WORDS) && K.NOT_SENT_WORDS.includes('not sent'), String(err));
    // a page that opens then: the session id waits for a keeper once, and the info after it not again
    await c.mirror('f').currentSessionId();
    const t1 = Date.now();
    const info = await c.mirror('f').freshInfo();
    check('3 · ... a page\'s info after that wait is what is known, at once', info.keeper === 'reconnecting' && Date.now() - t1 < 500, { ms: Date.now() - t1, info });
    check('3 · ... and no keeper was started for that folder', !existsSync(path.join(dir, 'keeper', 'keeper.cjs')));
    c.close();
    silent.close();
    delete process.env.HARNESS_KEEPER_WAIT_MS;
  }

  // 4 — two clients (two web apps) on one data folder, both starting a keeper at once
  {
    const s4 = await scenario('two');
    const c2 = new K.KeeperClient();
    await Promise.all([s4.client.connect(), c2.connect()]);
    track(s4.client.keeperPid, keeperCmd(s4.dir));
    track(c2.keeperPid, keeperCmd(s4.dir));
    await sleep(1500);
    const keepers = execFileSync('/bin/ps', ['-A', '-ww', '-o', 'pid=,command='], { encoding: 'utf8' }).split('\n').filter((l) => l.includes(keeperCmd(s4.dir)));
    check('4 · two clients starting at once: one keeper (both talk to the same pid)', keepers.length === 1 && s4.client.keeperPid === c2.keeperPid, keepers);
    const startsBefore = fakeRecs().filter((r) => r.kind === 'start').length;
    const ma = s4.client.mirror('both'), mb = c2.mirror('both');
    await Promise.all([ma.send('from web A'), mb.send('from web B')]);
    await until(() => results(ma.liveEvents()) >= 2 && results(mb.liveEvents()) >= 2, 15000);
    trackFakes();
    const starts = fakeRecs().filter((r) => r.kind === 'start').length - startsBefore;
    check('4 · both web apps\' messages to one film: one Alma process', starts === 1, starts);
    check('4 · each web app sees both messages and both answers', ['from web A', 'from web B'].every((t) => ma.liveEvents().some((e) => e.kind === 'user' && e.text === t) && mb.liveEvents().some((e) => e.kind === 'user' && e.text === t)));
    s4.client.close();
    c2.close();
  }

  // 5 — idle close and resume, interrupt, early switch, limit fallback, through the keeper
  {
    const s5 = await scenario('five', { HARNESS_ALMA_IDLE_MS: '900', HARNESS_CLAUDE_ACCOUNTS: `${path.join(root, 'acct1')}:${path.join(root, 'acct2')}`, HARNESS_ACCOUNT_RESUME_MARGIN_MS: '0' });
    const f = s5.client.mirror('five');
    await f.currentSessionId();
    await s5.keeperPid();
    const mark = fakeRecs().length;
    const recs = () => fakeRecs().slice(mark);
    await f.send('first hello');
    await until(() => results(f.liveEvents()) >= 1);
    trackFakes();
    const p1 = recs().find((r) => r.kind === 'start')!.pid;
    check('5 · idle close: the CLI is closed after the idle time (stdin, then it exits)', await until(() => recs().some((r) => r.pid === p1 && r.kind === 'exit'), 8000));
    await f.send('second hello');
    await until(() => results(f.liveEvents()) >= 2);
    trackFakes();
    const s2 = recs().filter((r) => r.kind === 'start')[1];
    check('5 · resume: the next message starts it again with --resume <the session>', !!s2?.resume && s2.resume === f.info().sessionId, s2);

    await f.send('#steps:6:400 a long one');
    await until(() => f.liveEvents().filter((e) => e.kind === 'tool_use').length >= 1);
    const r = await f.interrupt();
    check('5 · interrupt reaches the CLI and the turn ends', r.ok && await until(() => results(f.liveEvents()) >= 3) && recs().some((x) => x.kind === 'control' && x.subtype === 'interrupt'), r);

    await f.send('#use:0.97 close to the limit');
    const moved = () => f.liveEvents().filter((e) => e.kind === 'system' && e.text.startsWith('Alma moved to')).map((e) => (e as { text: string }).text);
    check('5 · early switch at 97%: "Alma moved to account 2 · account 1 at 97%, resets …"', await until(() => moved().length >= 1, 10000) && /^Alma moved to account 2 · account 1 at 97%, resets \S/.test(moved()[0]), moved());
    await f.send('after the move');
    await until(() => results(f.liveEvents()) >= 5, 10000);
    trackFakes();
    const s3 = recs().filter((x) => x.kind === 'start').at(-1)!;
    check('5 · ... and her next start runs on account 2 with the same session', s3.configDir === path.join(root, 'acct2') && s3.resume === f.info().sessionId, s3);
    check('5 · ... she is told with that message', recs().some((x) => x.kind === 'line' && x.text?.startsWith('<harness-note>Alma moved to account 2 · account 1 at 97%')));

    const reset = Math.round(Date.now() / 1000) + 3600;
    await f.send(`#limit:${reset} now the limit`);
    check('5 · limit fallback: "Alma moved to account 1 · account 2 reached its 5-hour limit, resets …"', await until(() => moved().length >= 2, 15000) && /^Alma moved to account 1 · account 2 reached its 5-hour limit, resets \S/.test(moved()[1]), moved());
    const cut = () => f.liveEvents().filter((e): e is Extract<ThreadEvent, { kind: 'task' }> => e.kind === 'task' && e.task.liveLine === 'cut off by the account limit');
    check('5 · ... its sub-agent\'s card says it was cut off', await until(() => cut().length >= 1, 5000), shape(f.liveEvents()).slice(-8));
    check('5 · ... and she is resumed on account 1 at once with the note', await until(() => recs().some((x) => x.kind === 'line' && x.configDir === path.join(root, 'acct1') && x.text?.includes('reached its 5-hour limit')), 10000));
    trackFakes();
    s5.client.close();
  }

  // 2 (without Next.js) — the web side's client goes away mid-turn and a new one comes: the turn goes on, the new
  // client's mirror has every event, and a page stream's Last-Event-ID from before gets exactly what it missed
  {
    const s2 = await scenario('webgone');
    const a = s2.client.mirror('gone');
    await a.currentSessionId();
    const k = await s2.keeperPid();
    const seen: number[] = [];
    a.subscribe((e) => seen.push(a.seqFor(e)));
    await a.send('#steps:6:500 the long turn');
    await until(() => a.liveEvents().filter((e) => e.kind === 'tool_use').length >= 2);
    trackFakes();
    const lastSeen = Math.max(...seen);
    s2.client.close(); // the web app dies
    await sleep(2500);
    const c2 = new K.KeeperClient({ spawn: false }); // the web app comes back
    const b = c2.mirror('gone');
    await b.currentSessionId();
    check('2c · the same keeper, still running the turn', c2.keeperPid === k && alive(k) && b.busy);
    await until(() => results(b.liveEvents()) >= 1, 20000);
    const all = b.liveEvents();
    // partial texts share their final's id by design (the page upserts them): duplicates are counted among finals
    const ids = all.filter((e) => !(e.kind === 'assistant_text' && e.partial)).map((e) => `${e.kind}:${e.id}`);
    check('2c · the turn finished; the new mirror has all 6 steps, the last text and the result, no duplicate', all.filter((e) => e.kind === 'tool_use').length === 6 && all.some((e) => e.kind === 'assistant_text' && e.text === 'Done after 6 steps.') && new Set(ids).size === ids.length);
    const missed = b.eventsSince(lastSeen) ?? [];
    const nums = missed.map((e) => b.seqFor(e));
    check('2c · a stream reconnecting with the old Last-Event-ID gets exactly what came after it', nums.length > 0 && nums.every((n) => n > lastSeen) && !nums.some((n) => seen.includes(n)) && all.filter((e) => b.seqFor(e) > lastSeen).length === nums.length, { lastSeen, n: nums.length });
    await b.send('and it goes on');
    check('2c · the live stream continues on the new client', await until(() => results(b.liveEvents()) >= 2, 10000));
    trackFakes();
    c2.close();
  }

  // 6 — the keeper killed mid-turn
  {
    const s6 = await scenario('six');
    const f = s6.client.mirror('six');
    await f.currentSessionId();
    const k1 = await s6.keeperPid();
    const mark = fakeRecs().length;
    await f.send('#steps:30:400 a turn that is cut');
    await until(() => f.liveEvents().filter((e) => e.kind === 'tool_use').length >= 2);
    trackFakes();
    const orphan = fakeRecs().slice(mark).find((r) => r.kind === 'start')!.pid;
    check('6 · killed the keeper (SIGKILL, its exact pid)', stopExact(k1, 'SIGKILL') && await until(() => !alive(k1), 5000));
    check('6 · its Alma is left running as an orphan', alive(orphan));
    // the client reconnects by itself and starts a new keeper; the new keeper's start sweeps the orphan
    check('6 · the web side reconnects to a new keeper', await until(() => s6.client.ready && s6.client.keeperPid !== k1, 20000), s6.client.lastError);
    track(s6.client.keeperPid, keeperCmd(s6.dir));
    const sys = () => f.liveEvents().filter((e) => e.kind === 'system').map((e) => (e as { text: string }).text);
    check('6 · the existing orphan rule ended it ("An earlier Alma session … was stopped.")', await until(() => sys().some((t) => t.startsWith('An earlier Alma session from before a restart')) && !alive(orphan), 15000), { sys: sys(), orphanAlive: alive(orphan) });
    check('6 · the thread says plainly that the turn was cut', sys().some((t) => t.startsWith("Alma's keeper stopped while she was working, so her turn was cut")), sys());
    await f.send('carry on');
    check('6 · her next message resumes the session and carries the note', await until(() => fakeRecs().slice(mark).some((r) => r.kind === 'line' && r.text?.includes('carry on') && r.text.includes("Alma's keeper) stopped while you were working")), 10000));
    await until(() => results(f.liveEvents()) >= 1);
    trackFakes();
    s6.client.close();
  }

  // 7 — going back (docs/keeper.md "Going back"): the web app stopped, keeper-ctl restart-when-idle ends the keeper and
  // its idle Almas for good; nothing starts it again, no Alma is left running, the in-process way finds nothing to sweep
  {
    const s7 = await scenario('back');
    const f = s7.client.mirror('back');
    await f.currentSessionId();
    const k = await s7.keeperPid();
    const mark = fakeRecs().length;
    await f.send('hello before going back');
    await until(() => results(f.liveEvents()) >= 1);
    trackFakes();
    const alma = fakeRecs().slice(mark).find((r) => r.kind === 'start')!.pid;
    s7.client.close(); // 2. the web app is stopped
    const ctl = (what: string): string => {
      try { return execFileSync(process.execPath, [path.join(WT, 'node_modules', '.bin', 'tsx'), 'scripts/keeper-ctl.ts', what], { cwd: WT, env: { ...process.env, HARNESS_DIR: s7.dir }, encoding: 'utf8', timeout: 60_000 }); } catch (e) { return String((e as { stdout?: string }).stdout ?? e); }
    };
    const said = ctl('restart-when-idle');
    check('7 · keeper-ctl restart-when-idle is taken', said.includes('"restartPending": true'), said.slice(0, 300));
    check('7 · the keeper exits and closes her Alma (stdin, then she exits)', await until(() => !alive(k) && !alive(alma), 15000) && fakeRecs().some((r) => r.pid === alma && r.kind === 'exit'));
    await sleep(1500);
    const st = ctl('status');
    const keepers = execFileSync('/bin/ps', ['-A', '-ww', '-o', 'pid=,command='], { encoding: 'utf8' }).split('\n').filter((l) => l.includes(keeperCmd(s7.dir)));
    check('7 · keeper-ctl status then says no keeper, and none was started again', st.startsWith('no keeper answered') && keepers.length === 0, { st: st.slice(0, 200), keepers });
    check('7 · its socket and lock are gone', !existsSync(s7.client.paths.socket) && !existsSync(s7.client.paths.lockFile));
    const procs = existsSync(path.join(s7.dir, 'alma-procs.json')) ? JSON.parse(readFileSync(path.join(s7.dir, 'alma-procs.json'), 'utf8')) as Record<string, unknown> : {};
    check('7 · no Alma left on record, so the in-process way starts clean', !procs.back, procs);
  }
  // 9 — restart when idle never cuts a turn and never loses a message (a sub-agent ended, the CLI took a turn of its
  // own, and a keeper that closed her 0.5 s into it would wait 120 s for her to exit and kill her)
  {
    const s9 = await scenario('nine', { HARNESS_KEEPER_RESTART_QUIET_MS: '1500' });
    const klog = () => (existsSync(process.env.HARNESS_KEEPER_LOG!) ? readFileSync(process.env.HARNESS_KEEPER_LOG!, 'utf8') : '');
    const closingTook = () => [...klog().matchAll(/exiting for a restart \(closing took (\d+) ms\)/g)].map((x) => Number(x[1]));
    const cutLines = (evs: ThreadEvent[]) => evs.filter((e) => e.kind === 'system' && e.text.startsWith("Alma's keeper stopped while she was working"));
    const newKeeper = async (old: number): Promise<number> => {
      await until(() => s9.client.ready && !!s9.client.keeperPid && s9.client.keeperPid !== old, 20000);
      track(s9.client.keeperPid, keeperCmd(s9.dir));
      return s9.client.keeperPid!;
    };

    // 9a — the turn the CLI takes by itself when a sub-agent ends (it begins a moment after the end, looks for a few
    // seconds and starts another sub-agent): the restart waits for all of it, then happens
    const f = s9.client.mirror('nine');
    await f.currentSessionId();
    const k1 = await s9.keeperPid();
    const mark = fakeRecs().length;
    const recs = () => fakeRecs().slice(mark);
    await f.send('#agent:1500 #ownturn:4:700:1500 make the board');
    await until(() => results(f.liveEvents()) >= 1);
    trackFakes();
    const alma = recs().find((r) => r.kind === 'start')!.pid;
    const asked = (await s9.client.call('restartWhenIdle', undefined, { on: true })) as { restartPending: boolean; closing: boolean };
    check('9a · restart when idle asked while her sub-agent runs: pending, not closing', asked.restartPending && !asked.closing, asked);
    check('9a · the keeper exits once all of it is done', await until(() => !alive(k1), 40000, 100), klog().slice(-600));
    const mine = recs().filter((r) => r.pid === alma);
    const ownAt = mine.findIndex((r) => r.kind === 'own-turn');
    const lastResult = mine.map((r) => r.kind).lastIndexOf('result');
    const closedAt = mine.findIndex((r) => r.kind === 'stdin-closed');
    check('9a · her own turn ran and her stdin was closed only after her last result (the second sub-agent\'s turn)', ownAt >= 0 && mine.filter((r) => r.kind === 'result').length >= 3 && closedAt > lastResult, mine.map((r) => r.kind));
    check('9a · her CLI exited by itself (exit 0), not killed', mine.some((r) => r.kind === 'exit' && (r as { code?: number }).code === 0), mine.map((r) => r.kind));
    check('9a · closing her took seconds, not two minutes', closingTook().length === 1 && closingTook()[0] < 5000, closingTook());
    const k2 = await newKeeper(k1);
    await f.currentSessionId();
    await sleep(500);
    check('9a · the next keeper finds no cut turn (no "turn was cut" line)', !/left work under way/.test(klog()) && cutLines(f.liveEvents()).length === 0, klog().slice(-400));

    // 9b — a message sent while the keeper closes (an Alma slow to exit holds the closing open): it calls the closing
    // off and is taken at once, nothing is refused or cut; the restart happens at the next quiet moment
    const g = s9.client.mirror('nine-b');
    const h = s9.client.mirror('nine-c');
    await g.currentSessionId();
    const markB = fakeRecs().length;
    const recsB = () => fakeRecs().slice(markB);
    await g.send('#slowexit:4000 hello');
    await until(() => results(g.liveEvents()) >= 1);
    trackFakes();
    const almaB = recsB().find((r) => r.kind === 'start')!.pid;
    await s9.client.call('restartWhenIdle', undefined, { on: true });
    const closingNow = async () => ((await s9.client.call('status')) as { closing: boolean }).closing;
    check('9b · the keeper starts closing (her stdin closed, her CLI slow to exit)', await until(closingNow, 10000, 50) && await until(() => recsB().some((r) => r.pid === almaB && r.kind === 'stdin-closed'), 3000));
    const t0 = Date.now();
    let err: unknown;
    try { await Promise.all([g.send('sent while the keeper closes', undefined, 'k-closing-1'), h.send('to another film while it closes')]); } catch (e) { err = e; }
    check('9b · both messages are taken at once (no refusal, no wait for the next keeper)', !err && Date.now() - t0 < 3000, String(err));
    check('9b · the closing was called off by the message; the same keeper stays', /restart when idle: called off \(a message for film nine-/.test(klog()) && alive(k2) && !(await closingNow()));
    check('9b · each message gets its answer (hers once, from a fresh CLI that resumes her session after the old one exits)',
      await until(() => results(g.liveEvents()) >= 2 && results(h.liveEvents()) >= 1, 20000)
      && recsB().filter((r) => r.kind === 'line' && r.text?.includes('sent while the keeper closes')).length === 1
      && recsB().some((r) => r.kind === 'start' && r.pid !== almaB && r.resume === g.info().sessionId), recsB().map((r) => r.kind));
    trackFakes();
    check('9b · the old CLI exited by itself (exit 0), not killed', recsB().some((r) => r.pid === almaB && r.kind === 'exit' && (r as { code?: number }).code === 0));
    check('9b · the restart still happens once all is quiet', await until(() => !alive(k2), 30000, 100), klog().slice(-600));
    check('9b · ... and closing her and the other film\'s Alma took seconds', closingTook().length === 2 && closingTook()[1] < 5000, closingTook());
    await newKeeper(k2);
    await g.currentSessionId();
    await h.currentSessionId();
    await sleep(500);
    check('9b · no turn was cut (no "turn was cut" line in either thread)', !/left work under way/.test(klog()) && cutLines(g.liveEvents()).length === 0 && cutLines(h.liveEvents()).length === 0, klog().slice(-400));
    trackFakes();
    s9.client.close();
  }
}

// -------------------------------------------------------------------------------------------------------------- web

interface Web { pid: number; port: number; base: string; log: string }
function startWeb(kind: 'dev' | 'start', port: number, dir: string): Web {
  const log = path.join(root, `web-${kind}-${port}-${Date.now().toString(36)}.log`);
  const env = { ...process.env, HARNESS_DIR: dir, HARNESS_KEEPER: '1', HARNESS_KEEPER_LOG: path.join(root, 'keeper-web.log'), PORT: String(port) };
  const out = openSync(log, 'a');
  const child: ChildProcess = spawn(process.execPath, [path.join(WT, 'node_modules', '.bin', 'next'), kind, '-H', '127.0.0.1', '-p', String(port)], { cwd: WT, env, stdio: ['ignore', out, out], detached: true });
  track(child.pid, 'next');
  return { pid: child.pid!, port, base: `http://127.0.0.1:${port}`, log };
}
async function webUp(w: Web, ms = 120000): Promise<boolean> {
  return until(async () => { try { return (await fetch(`${w.base}/api/keeper`)).ok; } catch { return false; } }, ms, 500);
}
/** Stops a web app by its exact pid, and its worker (next's own child) if it outlives it; the keeper is never one. */
async function stopWeb(w: Web): Promise<boolean> {
  const kids = childrenOf(w.pid).filter((c) => !c.command.includes('hitchcock-harness-keeper') && !c.command.includes('fake-claude'));
  for (const k of kids) track(k.pid, k.command.split(' ')[0]);
  stopExact(w.pid, 'SIGTERM');
  const ok = await until(() => !alive(w.pid), 15000, 100);
  for (const k of kids) if (alive(k.pid)) { await until(() => !alive(k.pid), 5000, 100); if (alive(k.pid)) stopExact(k.pid, 'SIGTERM'); }
  return ok && kids.every((k) => !alive(k.pid));
}
/** An SSE reader of the thread stream: every data frame with its id. */
function sse(url: string, lastId?: number) {
  const frames: { id?: number; ev?: ThreadEvent; event?: string }[] = [];
  const ctl = new AbortController();
  const done = (async () => {
    try {
      const r = await fetch(url, { headers: lastId ? { 'Last-Event-ID': String(lastId) } : {}, signal: ctl.signal });
      const reader = r.body!.getReader();
      const dec = new TextDecoder();
      let buf = '';
      for (;;) {
        const { value, done: end } = await reader.read();
        if (end) break;
        buf += dec.decode(value, { stream: true });
        let i: number;
        while ((i = buf.indexOf('\n\n')) >= 0) {
          const block = buf.slice(0, i);
          buf = buf.slice(i + 2);
          const f: { id?: number; ev?: ThreadEvent; event?: string } = {};
          for (const line of block.split('\n')) {
            if (line.startsWith('id: ')) f.id = Number(line.slice(4));
            else if (line.startsWith('event: ')) f.event = line.slice(7);
            else if (line.startsWith('data: ') && !f.event) { try { f.ev = JSON.parse(line.slice(6)) as ThreadEvent; } catch { /* not ours */ } }
          }
          if (f.ev || f.id) frames.push(f);
        }
      }
    } catch { /* aborted, or the server went away */ }
  })();
  return { frames, stop: () => ctl.abort(), done };
}

async function web(): Promise<void> {
  K ??= await import('../src/server/keeper/client');
  const dir = path.join(root, 'h-web');
  process.env.HARNESS_DIR = dir;
  const film = 'library';
  const base = (w: Web) => `${w.base}/api/films/${film}`;
  let w = startWeb('dev', DEV_PORT, dir);
  check('2 · the dev web app started (HARNESS_KEEPER=1)', await webUp(w), readFileSync(w.log, 'utf8').slice(-800));
  const th0 = await fetch(`${base(w)}/thread`);
  check('2 · the thread route answers', th0.ok, th0.status);
  const watch = new K.KeeperClient({ spawn: false, watch: true }); // the test's own look at the keeper: never starts one, not a web app
  const truth = watch.mirror(film);
  await truth.currentSessionId();
  track(watch.keeperPid, keeperCmd(dir));
  let kpid = watch.keeperPid!;
  check('2 · the web app started the keeper, detached from it (its own process group)', alive(kpid) && execFileSync('/bin/ps', ['-o', 'pgid=', '-p', String(kpid)], { encoding: 'utf8' }).trim() === String(kpid));

  const s1 = sse(`${base(w)}/thread/stream`);
  await sleep(500);
  const post = await fetch(`${base(w)}/thread`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text: '#steps:8:900 the long turn', context: { film, page: '/library', pinned: '', selected: [] }, key: 'p-long-1' }) });
  check('2 · a message is taken (202)', post.status === 202, post.status);
  await until(() => s1.frames.filter((f) => f.ev?.kind === 'tool_use').length >= 2, 30000);
  trackFakes();
  const lastSeen = Math.max(...s1.frames.map((f) => f.id ?? 0));
  const seenBefore = s1.frames.filter((f) => f.ev).map((f) => f.id!);
  check('2 · stopped the web app mid-turn (its exact pid and its worker)', await stopWeb(w));
  s1.stop();
  check('2 · the keeper did not notice: alive, and the turn goes on', alive(kpid) && truth.busy);
  const midTools = truth.liveEvents().filter((e) => e.kind === 'tool_use').length;
  await sleep(2500);
  check('2 · ... steps keep coming while no web app runs', truth.liveEvents().filter((e) => e.kind === 'tool_use').length > midTools);

  w = startWeb('dev', DEV_PORT, dir);
  check('2 · the web app started again', await webUp(w));
  const s2 = sse(`${base(w)}/thread/stream`, lastSeen);
  const n2 = sse(`${w.base}/api/notify`); // the page's notices: her reply landed
  check('2 · the turn finished', await until(() => results(truth.liveEvents()) >= 1, 30000));
  const longResult = truth.liveEvents().find((e) => e.kind === 'result')!;
  const turnNotices = () => n2.frames.filter((f) => (f.ev as unknown as { id?: string } | undefined)?.id === `turn:${longResult.id}`).length;
  check('2 · the notice "her reply landed" for that turn comes once on the new web app', await until(() => turnNotices() >= 1, 15000) && (await sleep(2500), turnNotices() === 1), turnNotices());
  n2.stop();
  await until(() => s2.frames.some((f) => f.ev?.kind === 'result'), 10000);
  const hist = (await (await fetch(`${base(w)}/thread`)).json()) as ThreadEvent[];
  const ids = hist.map((e) => `${e.kind}:${e.id}`);
  const finals = truth.liveEvents().filter((e) => !(e.kind === 'assistant_text' && e.partial));
  check('2 · the thread (GET) has no duplicate', new Set(ids).size === ids.length, ids.filter((x, i) => ids.indexOf(x) !== i));
  check('2 · ... and none missing: every final event the keeper emitted is there', finals.every((e) => ids.includes(`${e.kind}:${e.id}`)), finals.filter((e) => !ids.includes(`${e.kind}:${e.id}`)).map((e) => `${e.kind}:${e.id}`));
  check('2 · ... all 8 steps, the last text and the result', hist.filter((e) => e.kind === 'tool_use').length === 8 && hist.some((e) => e.kind === 'assistant_text' && e.text === 'Done after 8 steps.') && hist.some((e) => e.kind === 'result'));
  const after = s2.frames.filter((f) => f.ev).map((f) => f.id!);
  const want = truth.liveEvents().map((e) => truth.seqFor(e)).filter((n) => n > lastSeen);
  check('2 · the stream reconnecting with Last-Event-ID gets exactly what it missed (no repeat, no gap)', after.every((n) => n > lastSeen) && !after.some((n) => seenBefore.includes(n)) && want.every((n) => after.includes(n)), { lastSeen, after: after.slice(0, 5), missing: want.filter((n) => !after.includes(n)).slice(0, 5) });
  const post2 = await fetch(`${base(w)}/thread`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text: 'and the live stream goes on', key: 'p-next-1' }) });
  check('2 · the live stream continues: a new message and its answer arrive on it', post2.status === 202 && await until(() => s2.frames.filter((f) => f.ev?.kind === 'result').length >= 2, 15000));

  // 2b — Next's own restart of its server child (the memory restart; a change of next.config makes the same exit 77 and
  // the same fresh child): mid-turn, the keeper and the turn go on, the reply arrives once
  {
    const worker = () => childrenOf(w.pid).filter((c) => !c.command.includes('hitchcock-harness-keeper') && !c.command.includes('fake-claude'));
    const child1 = worker()[0]?.pid;
    const before = results(truth.liveEvents());
    const p = await fetch(`${base(w)}/thread`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text: '#steps:8:700 the turn across a server child restart', key: 'p-child-1' }) });
    await until(() => truth.liveEvents().filter((e) => e.kind === 'tool_use').length >= 8 + 2, 20000);
    const cfg = path.join(WT, 'next.config.ts');
    const now = new Date();
    utimesSync(cfg, now, now); // the file's time only, never its words
    const swapped = await until(() => { const k = worker()[0]?.pid; return !!k && k !== child1 && !alive(child1!); }, 30000, 200);
    check('2b · Next restarted its server child mid-turn (exit 77, a fresh child)', p.status === 202 && !!child1 && swapped, { child1, now: worker() });
    for (const k of worker()) track(k.pid, k.command.split(' ')[0]);
    check('2b · the keeper did not notice (same pid, the turn still running or done)', alive(kpid) && watch.keeperPid === kpid);
    check('2b · the web app answers again', await webUp(w, 60000));
    check('2b · the turn finished', await until(() => results(truth.liveEvents()) >= before + 1, 30000));
    const hist = (await (await fetch(`${base(w)}/thread`)).json()) as ThreadEvent[];
    const ids = hist.map((e) => `${e.kind}:${e.id}`);
    const res = truth.liveEvents().filter((e) => e.kind === 'result').at(-1)!;
    check('2b · the thread (GET) has that turn\'s reply once, no duplicate anywhere', new Set(ids).size === ids.length && ids.filter((x) => x === `result:${res.id}`).length === 1 && hist.filter((e) => e.kind === 'assistant_text' && e.text === 'Done after 8 steps.').length === 2, ids.filter((x, i) => ids.indexOf(x) !== i));
  }

  // 2d — the keeper dies (SIGKILL, idle) while the web app runs: the next message starts a new keeper and is delivered once
  {
    const k1 = watch.keeperPid!;
    const mark = fakeRecs().length;
    const almaPid = (await (await fetch(`${w.base}/api/keeper`)).json() as { sessions: { film: string; pid?: number }[] }).sessions.find((x) => x.film === film)?.pid;
    if (almaPid) track(almaPid, fake);
    check('2d · killed the keeper (SIGKILL, its exact pid)', stopExact(k1, 'SIGKILL') && await until(() => !alive(k1), 5000));
    const r = await fetch(`${base(w)}/thread`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text: 'sent the moment the keeper died', key: 'p-died-1' }) });
    check('2d · the message sent at once is taken (202) and reaches a CLI exactly once', r.status === 202 && await until(() => fakeRecs().slice(mark).filter((x) => x.kind === 'line' && x.text?.includes('sent the moment the keeper died')).length === 1, 20000) && (await sleep(1500), fakeRecs().slice(mark).filter((x) => x.kind === 'line' && x.text?.includes('sent the moment the keeper died')).length === 1), r.status);
    trackFakes();
    const st = (await (await fetch(`${w.base}/api/keeper`)).json()) as { pid: number };
    track(st.pid, keeperCmd(dir));
    check('2d · ... by a new keeper, and the dead keeper\'s Alma is gone (no orphan)', st.pid !== k1 && alive(st.pid) && (!almaPid || await until(() => !alive(almaPid), 15000)), { new: st.pid, almaPid, almaAlive: almaPid ? alive(almaPid) : null });
    await until(() => watch.ready && watch.keeperPid === st.pid, 10000);
    kpid = st.pid;
  }

  // 3 — through the route: the page's key twice (a retry after the web app died before answering) is one message
  const dupBody = JSON.stringify({ text: 'tap to retry, the same bubble', key: 'p-retry-7' });
  const r1 = (await (await fetch(`${base(w)}/thread`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: dupBody })).json()) as { event: ThreadEvent };
  const r2 = (await (await fetch(`${base(w)}/thread`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: dupBody })).json()) as { event: ThreadEvent };
  await sleep(800);
  check('3 · the route: the same page key twice is one message (same id, one line to the CLI)', r1.event.id === r2.event.id && fakeRecs().filter((r) => r.kind === 'line' && r.text?.includes('tap to retry, the same bubble')).length === 1);

  // 3 — a message sent the instant the keeper is replaced: taken by the old one or the new one, never lost
  const restart = await fetch(`${w.base}/api/keeper`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ restart: 'when-idle' }) });
  check('3 · restart when idle is accepted and shown', restart.ok && ((await restart.json()) as { restartPending?: boolean }).restartPending === true);
  await until(() => !alive(kpid), 10000, 20);
  const during = await fetch(`${base(w)}/thread`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text: 'sent while the keeper restarts', key: 'p-during-1' }) });
  check('3 · a message sent while the keeper restarts is taken (202) and delivered once', during.status === 202 && await until(() => fakeRecs().filter((r) => r.kind === 'line' && r.text?.includes('sent while the keeper restarts')).length === 1, 15000), during.status);
  trackFakes();
  const st = (await (await fetch(`${w.base}/api/keeper`)).json()) as { pid: number };
  track(st.pid, keeperCmd(dir));
  check('3 · ... by a new keeper (the old one exited cleanly)', st.pid !== kpid && !alive(kpid));
  watch.close();
  check('web · stopped the web app', await stopWeb(w));
}

// ------------------------------------------------------------------------------------------------------------ built

async function built(): Promise<void> {
  K ??= await import('../src/server/keeper/client');
  const dir = path.join(root, 'h-built');
  process.env.HARNESS_DIR = dir;
  const t0 = Date.now();
  try {
    execFileSync(process.execPath, [path.join(WT, 'node_modules', '.bin', 'next'), 'build'], { cwd: WT, env: { ...process.env, HARNESS_KEEPER: '1' }, stdio: 'pipe', timeout: 600_000 });
    check(`8 · next build (${Math.round((Date.now() - t0) / 1000)} s)`, true);
  } catch (e) {
    check('8 · next build', false, String((e as { stdout?: Buffer }).stdout ?? e).slice(-1500));
    return;
  }
  const w = startWeb('start', BUILT_PORT, dir);
  check('8 · next start with the keeper', await webUp(w, 60000), readFileSync(w.log, 'utf8').slice(-800));
  const film = 'settings';
  const s = sse(`${w.base}/api/films/${film}/thread/stream`);
  const r = await fetch(`${w.base}/api/films/${film}/thread`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text: '#steps:3:200 a turn on the built app', key: 'p-built-1' }) });
  check('8 · a turn works on the built app (202, then its result on the stream)', r.status === 202 && await until(() => s.frames.some((f) => f.ev?.kind === 'result'), 30000), r.status);
  trackFakes();
  const st = (await (await fetch(`${w.base}/api/keeper`)).json()) as { pid: number };
  track(st.pid, keeperCmd(dir));
  // no real films here: the thread pages and routes are opened
  for (const p of ['/', '/films/settings', '/settings', `/api/films/${film}/thread`]) await fetch(`${w.base}${p}`).catch(() => undefined);
  await sleep(1000);
  const webTree = [w.pid, ...childrenOf(w.pid).filter((c) => !c.command.includes('keeper') && !c.command.includes('fake-claude')).map((c) => c.pid)];
  memory.builtWeb = webTree.reduce((n, p) => n + rssMb(p), 0);
  memory.builtKeeper = rssMb(st.pid);
  check(`8 · memory · built web app ${memory.builtWeb} MB (${webTree.length} process${webTree.length > 1 ? 'es' : ''}), keeper ${memory.builtKeeper} MB`, memory.builtWeb > 0 && memory.builtKeeper > 0);
  s.stop();
  check('8 · stopped the built web app', await stopWeb(w));
}

// ----------------------------------------------------------------------------------------------------------- the run

const memory: Record<string, number> = {};
async function main(): Promise<void> {
  const part = process.argv[2] ?? 'all';
  try {
    if (part === 'unit' || part === 'all') await unit();
    if (part === 'web' || part === 'all') await web();
    if (part === 'built' || part === 'all') await built();
  } catch (e) {
    check('the run itself', false, e instanceof Error ? e.stack : String(e));
  } finally {
    await sleep(500);
    trackFakes();
    // a keeper of this run's folders that a client started but the run never saw (its path is this run's own)
    for (const l of execFileSync('/bin/ps', ['-A', '-ww', '-o', 'pid=,command='], { encoding: 'utf8' }).split('\n')) {
      const m = /^\s*(\d+)\s+(.*)$/.exec(l);
      if (m && m[2].includes(keeperCmd(root))) track(Number(m[1]), keeperCmd(root));
    }
    // keepers first (they end their own Almas), then any stand-in or server left: each by its exact, checked pid
    const order = [...started].sort((a, b) => Number(b[1].includes('keeper')) - Number(a[1].includes('keeper')));
    for (const [pid] of order) if (alive(pid)) stopExact(pid, 'SIGTERM');
    await until(() => [...started.keys()].every((p) => !alive(p)), 8000, 100);
    for (const [pid] of started) if (alive(pid)) stopExact(pid, 'SIGKILL');
    const left = [...started.keys()].filter(alive);
    console.log(`pids started: ${[...started.keys()].join(' ')}`);
    check('every process this run started is stopped', left.length === 0, left.map((p) => `${p} ${ps(p)}`));
    console.log(`memory MB: ${JSON.stringify(memory)}`);
    console.log(`${checks - failed}/${checks} checks passed`);
    if (process.env.KEEP !== '1') rmSync(root, { recursive: true, force: true });
    else console.log(`kept ${root}`);
    process.exit(failed ? 1 : 0);
  }
}
void main();
