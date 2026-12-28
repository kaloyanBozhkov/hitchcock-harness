// The keeper (docs/keeper.md): a plain Node process that owns the Almas, so the web app can restart without cutting a
// turn. It runs the same AlmaSession code as the in-process way (process.ts and everything it uses) and serves it to
// the web app over a unix socket in the harness data folder. Started by the web app (client.ts), bundled first, with
// `node keeper.cjs hitchcock-harness-keeper <harness folder> <mode>`. It restarts only when asked, once every Alma is idle.
import { createHash, randomBytes } from 'node:crypto';
import { closeSync, chmodSync, existsSync, mkdirSync, openSync, readFileSync, renameSync, unlinkSync, writeFileSync, writeSync } from 'node:fs';
import net from 'node:net';
import path from 'node:path';
import type { AlmaModel, HarnessContext, TaskCard, ThreadEvent } from '../types';
import { claudeConfig } from '../claude/config';
import { allAlmas, findTaskOwner, getAlma, onServerStart, reserveChanged, type AlmaSession } from '../claude/process';
import { bootId, procOps } from '../claude/procs';
import {
  KEEPER_MARKER, PROTOCOL, keeperMode, keeperPaths, lineReader,
  type ClientMsg, type KeeperIdentity, type KeeperLock, type KeeperMsg, type SessionState, type Snapshot,
} from './protocol';

const cfg = claudeConfig();
const mode = keeperMode();
const paths = keeperPaths(cfg.harnessDir, mode);
const identity: KeeperIdentity = { harnessDir: path.resolve(cfg.harnessDir), filmRepo: cfg.filmRepo, claudeBin: cfg.claudeBin, mode, protocol: PROTOCOL };
const token = randomBytes(24).toString('hex');
const startedAtMs = Date.now();
const MAX_UNREAD = 64 << 20;       // a client this far behind is cut off; it reconnects and gets fresh snapshots
const SENT_KEEP_MS = 10 * 60_000;  // how long a send's client key is remembered (the same key again is the same message)

const log = (...a: unknown[]): void => console.log(new Date().toISOString(), `[keeper ${process.pid}]`, ...a);

// ---- one keeper per socket

function readLock(): KeeperLock | undefined {
  try { return JSON.parse(readFileSync(paths.lockFile, 'utf8')) as KeeperLock; } catch { return undefined; }
}

/** Is the pid in `lock` a live keeper of this folder and mode (command line, start time)? */
async function isKeeper(lock: KeeperLock): Promise<boolean> {
  if (!Number.isInteger(lock.pid) || lock.pid <= 1 || lock.pid === process.pid) return false;
  const p = await procOps.ps(lock.pid);
  if (!p) return false;
  if (!p.command.includes(KEEPER_MARKER) || !p.command.includes(`${KEEPER_MARKER} ${paths.dir} ${mode}`)) return false;
  return !lock.startedAt || p.startedAt === lock.startedAt;
}

function writeLock(lock: KeeperLock): void {
  const tmp = `${paths.lockFile}.${process.pid}.tmp`;
  writeFileSync(tmp, JSON.stringify(lock, null, 2) + '\n', { mode: 0o600 });
  renameSync(tmp, paths.lockFile);
}

async function takeLock(): Promise<boolean> {
  mkdirSync(paths.dir, { recursive: true });
  const mine: KeeperLock = { pid: process.pid, startedAt: '', boot: bootId, token, socket: paths.socket, at: new Date().toISOString() };
  for (let attempt = 0; attempt < 4; attempt++) {
    try {
      const fd = openSync(paths.lockFile, 'wx', 0o600);
      try { writeSync(fd, JSON.stringify(mine, null, 2) + '\n'); } finally { closeSync(fd); }
      return true;
    } catch (e) {
      if ((e as NodeJS.ErrnoException).code !== 'EEXIST') throw e;
    }
    const text = (() => { try { return readFileSync(paths.lockFile, 'utf8'); } catch { return ''; } })();
    let other: KeeperLock | undefined;
    try { other = JSON.parse(text) as KeeperLock; } catch { other = undefined; }
    if (other && (await isKeeper(other))) { log(`another keeper (pid ${other.pid}) holds ${paths.lockFile}; exiting`); return false; }
    if (!text && attempt === 0) { await sleep(200); continue; } // a keeper is writing it right now
    // stale (its keeper is gone): moved aside, and only if it is still the file that was judged stale
    const aside = `${paths.lockFile}.stale.${process.pid}`;
    try {
      renameSync(paths.lockFile, aside);
      const moved = readFileSync(aside, 'utf8');
      if (moved !== text) { try { renameSync(aside, paths.lockFile); } catch { /* gone */ } }
      else unlinkSync(aside);
    } catch { /* another newcomer moved it first */ }
    await sleep(50 + Math.random() * 100);
  }
  return false;
}

/** Something answers on the socket. */
function answers(sock: string): Promise<boolean> {
  return new Promise((resolve) => {
    const s = net.connect(sock);
    const t = setTimeout(() => { s.destroy(); resolve(true); }, 1500); // listening but slow: someone is there
    s.once('connect', () => { clearTimeout(t); s.destroy(); resolve(true); });
    s.once('error', () => { clearTimeout(t); resolve(false); });
  });
}

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

// ---- sessions and their clients

class Client {
  authed = false;
  subbed = false;
  /** A look from outside (keeper-ctl, a test), not a web app: it never hides or makes the gap of "no web app". */
  watch = false;
  /** Bytes of snapshots written and not yet read: they never count as "behind". The snapshots sent on a connect are
   *  written in one go, and once the sessions' buffers together passed MAX_UNREAD every new web app was cut off the
   *  moment it connected, for ever (no Alma could be reached after a swap). */
  private snapBytes = 0;
  constructor(readonly sock: net.Socket) { sock.on('drain', () => { this.snapBytes = 0; }); }
  send(msg: KeeperMsg): void {
    if (this.sock.destroyed) return;
    const line = JSON.stringify(msg) + '\n';
    if (msg.t === 'snap') this.snapBytes += Buffer.byteLength(line);
    else if (this.sock.writableLength > MAX_UNREAD + this.snapBytes) {
      log('a client fell too far behind; cut off (it reconnects)');
      this.sock.destroy();
      return;
    }
    this.sock.write(line);
  }
}

const clients = new Set<Client>();
const attached = new Set<string>();
const lastState = new Map<string, string>();
const stateSoon = new Set<string>();
let clientLeftAt: number | undefined;
let restartPending = false;
let closing = false;
const sent = new Map<string, { at: number; p: Promise<{ event: ThreadEvent; info: unknown }> }>();

/** A web app (not a watcher) other than `but` is connected. */
function webConnected(but?: Client): boolean {
  return [...clients].some((x) => x !== but && x.authed && !x.watch);
}

function broadcast(msg: KeeperMsg): void {
  for (const c of clients) if (c.subbed) c.send(msg);
}

function snapOf(a: AlmaSession): Snapshot {
  return { ...a.snapshot(), st: a.state(), info: a.info() };
}

/** The film's session, attached to the clients: a new one is announced with its snapshot before any of its events. */
function ensure(film: string): AlmaSession {
  const a = getAlma(film);
  if (!attached.has(film)) {
    attached.add(film);
    a.subscribe(
      (ev) => { active(); broadcast({ t: 'ev', film, seq: a.seqFor(ev), ev }); soonState(film); },
      (info) => { active(); broadcast({ t: 'info', film, info }); soonState(film); },
    );
    broadcast({ t: 'snap', film, snap: snapOf(a) });
    lastState.set(film, JSON.stringify(a.state()));
  }
  return a;
}
function ensureAll(): void {
  for (const a of allAlmas()) ensure(a.film);
}

/** After an event: the session's state once the code that emitted it has run on (send() queues just after emitting). */
function soonState(film: string): void {
  if (stateSoon.has(film)) return;
  stateSoon.add(film);
  queueMicrotask(() => { stateSoon.delete(film); pushState(film); });
}
function pushState(film: string): void {
  const st: SessionState = getAlma(film).state();
  const json = JSON.stringify(st);
  if (lastState.get(film) === json) return;
  lastState.set(film, json);
  active();
  broadcast({ t: 'st', film, st });
  noteWorking();
}

// ---- keeper-live.json: the films with work under way, so a keeper that died is known to have cut a turn

let liveJson = '';
function noteWorking(): void {
  const live: Record<string, { boot: string; since: string }> = {};
  let prev: Record<string, { boot: string; since: string }> = {};
  try { prev = JSON.parse(liveJson || '{}') as typeof prev; } catch { prev = {}; }
  for (const a of allAlmas()) if (a.state().working) live[a.film] = prev[a.film]?.boot === bootId ? prev[a.film] : { boot: bootId, since: new Date().toISOString() };
  // entries an earlier keeper left stay on record until this one has told their threads
  for (const [film, rec] of Object.entries(leftLive)) if (!live[film]) live[film] = rec;
  const json = JSON.stringify(live);
  if (json === liveJson) return;
  liveJson = json;
  try {
    const tmp = `${paths.liveFile}.${process.pid}.tmp`;
    writeFileSync(tmp, JSON.stringify(live, null, 2) + '\n');
    renameSync(tmp, paths.liveFile);
  } catch (e) { log('could not write', paths.liveFile, String(e)); }
}

const CUT_LINE = "Alma's keeper stopped while she was working, so her turn was cut. Send a message to carry on.";
const CUT_NOTE = "The harness process that ran you (Alma's keeper) stopped while you were working, and your turn was cut. Work you started (sub-agents, generations, file writes, commits) may be half done: check what landed before you carry on.";

/** What an earlier keeper left in keeper-live.json, read before this one listens (a client's first call rewrites it). */
let leftLive: Record<string, { boot: string; since: string }> = {};
function readLeftLive(): void {
  try { leftLive = JSON.parse(readFileSync(paths.liveFile, 'utf8')) as typeof leftLive; } catch { leftLive = {}; }
}

/** Films a keeper of another boot left with work under way: each thread says the turn was cut. */
function tellCutTurns(): void {
  const left = leftLive;
  leftLive = {};
  for (const [film, rec] of Object.entries(left)) {
    if (!rec || rec.boot === bootId) continue;
    log(`film ${film}: a keeper of another boot (${rec.boot}) left work under way since ${rec.since}; the thread is told`);
    ensure(film).note(CUT_LINE, CUT_NOTE);
  }
}

// ---- restart when idle
//
// It must never cut a turn and never lose a message (a sub-agent ends, the CLI takes a turn of its own with the result;
// a check that saw no message in flight would close her, she would start another sub-agent, so her CLI would not exit,
// and 120 s later it would be killed with the keeper's exit). So:
// - idle means no Alma working (a turn of the CLI's own included, AlmaSession.state), no send being taken, and no
//   Alma event for a quiet moment (a sub-agent's end and the CLI's own turn for it come a moment apart);
// - closing only closes stdin (endInput), never kills: each CLI finishes and exits by itself;
// - while closing, anything that means work (a send, a sub-agent's message, an Alma starting a turn of her own) calls
//   the closing off: the keeper stays, restartPending stays, and it tries again at the next quiet moment. A message is
//   taken by this keeper as usual; a CLI whose stdin was already closed lets it wait and resumes in a fresh process.
// - the exit itself is decided in one synchronous step with nothing in flight, so no message is taken after it; its
//   last word to each client (bye) says that a send still waiting for an answer was not taken (the next keeper takes it).

const QUIET_MS = Number(process.env.HARNESS_KEEPER_RESTART_QUIET_MS || 5000);
const SLOW_EXIT_MS = 120_000; // a CLI with nothing to do that has not exited this long after its stdin closed is logged
let lastActivity = Date.now();
let taking = 0;              // sends being taken (their AlmaSession.send has not queued them yet)
let closingRound = 0;        // which closing is under way; a call-off makes the round stale

function active(): void {
  lastActivity = Date.now();
}
function idleNow(): boolean {
  return taking === 0 && allAlmas().every((a) => !a.state().working);
}
function whoWorks(): string | undefined {
  if (taking) return 'a message is being taken';
  const a = allAlmas().find((x) => x.state().working);
  return a ? `film ${a.film} is working` : undefined;
}
/** Something that means work came while closing: the closing is called off and tried again at the next quiet moment. */
function callOff(why: string): void {
  active();
  if (!closing) return;
  closing = false;
  closingRound++;
  log(`restart when idle: called off (${why}); it waits for the next quiet moment`);
}
async function maybeRestart(): Promise<void> {
  if (!restartPending || closing || !idleNow() || Date.now() - lastActivity < QUIET_MS) return;
  closing = true;
  const round = ++closingRound;
  const live = () => closing && round === closingRound;
  log('restart when idle: every Alma is idle; closing them and exiting');
  const t0 = Date.now();
  let slowTold = false;
  for (const a of allAlmas()) a.endInput();
  for (;;) {
    await sleep(100);
    if (!live()) return;
    if (!restartPending) { callOff('cancelled'); return; }
    const busy = whoWorks();
    if (busy) { callOff(busy); return; }
    const open = allAlmas().filter((a) => a.alive);
    if (!open.length) break;
    for (const a of open) a.endInput(); // one started meanwhile (it would be working, so this is a safety net)
    if (!slowTold && Date.now() - t0 > SLOW_EXIT_MS) {
      slowTold = true;
      log(`restart when idle: ${open.map((a) => a.film).join(', ')} not exited ${Math.round(SLOW_EXIT_MS / 1000)} s after stdin closed, with nothing in flight; still waiting (nothing is killed)`);
    }
  }
  await sleep(500); // the records of their exits are written behind (procs.ts)
  // one synchronous step: nothing can be taken between this check and the exit
  if (!live() || !restartPending || whoWorks() || allAlmas().some((a) => a.alive)) {
    if (live()) callOff(whoWorks() ?? 'an Alma started again');
    return;
  }
  log(`exiting for a restart (closing took ${Date.now() - t0} ms)`);
  // the last word: nothing a client sends from here on is read, so a send still waiting for its answer was not taken
  // and the client sends it to the next keeper (client.ts); every send this keeper took has answered (taking is 0)
  for (const c of clients) if (c.authed) c.send({ t: 'bye' });
  process.exit(0);
}

function status(): unknown {
  return {
    pid: process.pid, boot: bootId, startedAt: new Date(startedAtMs).toISOString(), restartPending, closing, clients: [...clients].filter((c) => c.authed).length, mode,
    rssMb: Math.round(process.memoryUsage().rss / 1048576),
    sessions: allAlmas().map((a) => ({ film: a.film, pid: a.pid, ...a.state() })),
  };
}

// ---- the protocol

function sameIdentity(a: KeeperIdentity): string | undefined {
  if (a.protocol !== identity.protocol) return `protocol ${a.protocol} asked, this keeper speaks ${identity.protocol}`;
  for (const k of ['harnessDir', 'filmRepo', 'claudeBin', 'mode'] as const) if (a[k] !== identity[k]) return `${k} differs (${a[k]} asked, this keeper has ${identity[k]})`;
  return undefined;
}

async function call(op: string, film: string | undefined, args: Record<string, unknown>): Promise<unknown> {
  const need = (): string => { if (!film) throw new Error('no film'); return film; };
  switch (op) {
    case 'open': {
      const a = ensure(need());
      const sessionId = await a.currentSessionId();
      const info = args.fresh ? await a.freshInfo() : undefined;
      pushState(a.film);
      return { sessionId, ...(info ? { info } : {}) };
    }
    case 'send': {
      // the same key is the same message only for the same film and the same words: two pages' keys that happen to
      // match (a page's key is its clock and a counter) never swallow a different message
      const text = String(args.text ?? '');
      const key = typeof args.key === 'string' ? `${need()}\n${createHash('sha256').update(text).digest('hex').slice(0, 16)}\n${args.key}` : undefined;
      const hit = key ? sent.get(key) : undefined;
      if (hit) {
        // a message that was dropped on its way to her (she could not start, say) was none: the same key sends it again
        const was = await hit.p.catch(() => undefined);
        if (!was || ensure(need()).messageAt(was.event.id) !== 'dropped') return hit.p;
        const again = sent.get(key!);
        if (again && again !== hit) return again.p;
        sent.delete(key!);
      }
      // a message calls a restart's closing off and is taken here (it never waits for the next keeper)
      callOff(`a message for film ${need()}`);
      const a = ensure(need());
      taking++;
      const p = a.send(text, args.context as HarnessContext | undefined).then((event) => ({ event, info: a.info() }));
      void p.then(() => { taking--; }, () => { taking--; });
      if (key) {
        sent.set(key, { at: Date.now(), p });
        p.catch(() => sent.delete(key));
      }
      return p;
    }
    case 'messageAt': return ensure(need()).messageAt(String(args.id)) ?? null;
    case 'interrupt': return ensure(need()).interrupt();
    case 'setModel': {
      const a = ensure(need());
      const r = await a.setModel(args.model as AlmaModel);
      return { ...r, info: a.info() };
    }
    case 'findTaskOwner': return findTaskOwner(String(args.id))?.film ?? null;
    case 'stopTask': {
      callOff('a sub-agent is being stopped'); // its end gives the CLI a turn of its own
      const a = findTaskOwner(String(args.id));
      return a ? a.stopTask(String(args.id)) : { ok: false, error: 'no such task' };
    }
    case 'messageTask': {
      callOff('a message for a sub-agent'); // it is a message to Alma (she passes it on)
      const a = findTaskOwner(String(args.id));
      return a ? a.messageTask(String(args.id), String(args.message ?? '')) : { ok: false, error: 'no such task' };
    }
    case 'tellNext': ensure(need()).tellNext(String(args.line ?? ''), String(args.note ?? '')); return true;
    case 'tellNow': callOff('a note for Alma'); ensure(need()).tellNow(String(args.line ?? ''), String(args.note ?? '')); return true; // it is a message to her
    case 'hide': ensure(need()).hide((args.ids as string[]) ?? [], typeof args.resultId === 'string' ? args.resultId : undefined); return true;
    case 'learnEnded': {
      const cards = new Map(((args.cards as TaskCard[]) ?? []).map((c) => [c.id, c]));
      ensure(need()).learnEnded({ get: (id: string) => cards.get(id) });
      return true;
    }
    case 'reserveChanged': reserveChanged(); ensureAll(); return true;
    case 'status': return status();
    case 'restartWhenIdle': {
      restartPending = args.on !== false;
      log(restartPending ? 'asked to restart once every Alma is idle' : 'restart when idle: cancelled');
      void maybeRestart();
      return status();
    }
    default: throw new Error(`unknown op ${op}`);
  }
}

function onConnection(sock: net.Socket): void {
  const c = new Client(sock);
  clients.add(c);
  const helloTimer = setTimeout(() => { if (!c.authed) sock.destroy(); }, 5000);
  const read = lineReader((line) => {
    let msg: ClientMsg;
    try { msg = JSON.parse(line) as ClientMsg; } catch { sock.destroy(); return; }
    if (!c.authed) {
      if (msg.t !== 'hello' || msg.token !== token) { sock.destroy(); return; }
      const wrong = sameIdentity(msg.id);
      if (wrong) {
        log(`refused a client (pid ${msg.pid}): ${wrong}`);
        c.send({ t: 'hello', ok: false, error: `wrong keeper: ${wrong}` });
        sock.end();
        return;
      }
      c.authed = true;
      c.watch = msg.watch === true;
      clearTimeout(helloTimer);
      // the gap is news only when no web app was connected until now (a second web app during a swap saw it all)
      const gap = webConnected(c) ? undefined : clientLeftAt;
      c.send({ t: 'hello', ok: true, pid: process.pid, boot: bootId, startedAt: new Date(startedAtMs).toISOString(), clientLeftAt: gap, restartPending });
      return;
    }
    if (msg.t === 'sub') {
      ensureAll();
      c.subbed = true;
      for (const film of attached) c.send({ t: 'snap', film, snap: snapOf(getAlma(film)) });
      return;
    }
    if (msg.t === 'call') {
      const { id } = msg;
      call(msg.op, msg.film, msg.args ?? {}).then(
        (value) => c.send({ t: 'res', id, ok: true, value }),
        (e: unknown) => c.send({ t: 'res', id, ok: false, error: e instanceof Error ? e.message : String(e), code: (e as { code?: string }).code }),
      );
    }
  });
  sock.on('data', (chunk: Buffer) => { if (!read(chunk)) sock.destroy(); });
  sock.on('error', () => undefined);
  sock.on('close', () => {
    clearTimeout(helloTimer);
    const was = c.authed && !c.watch;
    clients.delete(c);
    if (was && !webConnected()) clientLeftAt = Date.now();
  });
}

// ---- start

async function main(): Promise<void> {
  if (process.argv[2] !== KEEPER_MARKER || path.resolve(process.argv[3] ?? '') !== paths.dir || process.argv[4] !== mode) {
    log(`started with arguments that do not match its configuration (${process.argv.slice(2).join(' ')}; expected ${KEEPER_MARKER} ${paths.dir} ${mode}); exiting`);
    process.exit(2);
  }
  if (paths.socket.length > 100) { log(`socket path too long for a unix socket: ${paths.socket}`); process.exit(2); }
  if (!(await takeLock())) process.exit(0);
  readLeftLive();
  let listening = false;
  process.on('exit', () => {
    // the files are ours only while the lock names this process
    if (readLock()?.pid !== process.pid) return;
    try { if (listening) unlinkSync(paths.socket); } catch { /* gone */ }
    try { unlinkSync(paths.lockFile); } catch { /* gone */ }
  });
  if (existsSync(paths.socket)) {
    if (await answers(paths.socket)) { log('another keeper answers on the socket; exiting'); unlinkSync(paths.lockFile); process.exit(0); }
    try { unlinkSync(paths.socket); } catch { /* gone */ }
  }
  const server = net.createServer(onConnection);
  await new Promise<void>((resolve, reject) => {
    const umask = process.umask(0o177); // the socket is born 600
    server.once('error', reject);
    server.listen(paths.socket, () => { process.umask(umask); resolve(); });
  });
  listening = true;
  chmodSync(paths.socket, 0o600);
  const me = await procOps.ps(process.pid);
  if (readLock()?.pid !== process.pid) { log('the lock was taken by another keeper meanwhile; exiting'); listening = false; server.close(); process.exit(0); }
  writeLock({ pid: process.pid, startedAt: me?.startedAt ?? '', boot: bootId, token, socket: paths.socket, at: new Date().toISOString() });
  log(`listening on ${paths.socket} (${mode}; harness ${paths.dir}; film repo ${cfg.filmRepo})`);

  // what a server start does in process today: stop an earlier Alma a crashed owner left, and stop ours at exit
  await onServerStart().catch((e: unknown) => log('sweep failed', String(e)));
  if (mode === 'dryrun') for (const sig of ['SIGTERM', 'SIGINT', 'SIGHUP'] as const) process.on(sig, () => process.exit(128 + (sig === 'SIGHUP' ? 1 : sig === 'SIGINT' ? 2 : 15)));
  tellCutTurns();
  ensureAll();
  noteWorking();

  // a safety net beside the per-event updates: every second, a state that changed without an event is told, a session
  // made inside process.ts is attached, the remembered send keys expire and a restart waiting for a quiet moment looks
  setInterval(() => {
    ensureAll();
    for (const film of attached) pushState(film);
    const old = Date.now() - SENT_KEEP_MS;
    for (const [k, v] of sent) if (v.at < old) sent.delete(k);
    void maybeRestart();
  }, 1000);
}

// an error in one film's code must not cut every film's turn: it is logged and the keeper goes on (as the web server did)
process.on('uncaughtException', (e) => log('uncaught', e instanceof Error ? e.stack : String(e)));
process.on('unhandledRejection', (e) => log('unhandled rejection', e instanceof Error ? e.stack : String(e)));

void main().catch((e: unknown) => { log('could not start', e instanceof Error ? e.stack : String(e)); process.exit(1); });
