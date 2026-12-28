// The web app's side of the keeper (docs/keeper.md). One connection per web process, kept on globalThis so a dev hot
// reload keeps it; a mirror of each film's session (RemoteAlma) that the routes, the thread reader and the notify hub
// read as they read an AlmaSession in process; and starting the keeper when nothing answers on its socket.
import { execFile, spawn } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { closeSync, copyFileSync, existsSync, mkdirSync, openSync, readFileSync, renameSync } from 'node:fs';
import net from 'node:net';
import path from 'node:path';
import type { AlmaModel, HarnessContext, TaskCard, ThreadEvent, ThreadInfo } from '../types';
import { childEnv } from '../childEnv';
import { claudeConfig } from '../claude/config';
import { hideable } from '../claude/quietTurns';
import { getSession } from '../claude/sessions';
import { MAX_BUFFER, trimBuffer } from '../claude/process';
import {
  KEEPER_MARKER, NOT_TAKEN, PROTOCOL, keeperMode, keeperPaths, lineReader,
  type ClientMsg, type KeeperIdentity, type KeeperLock, type KeeperMsg, type KeeperPaths, type SessionState, type Snapshot,
} from './protocol';

/** How long a call waits for the keeper (HARNESS_KEEPER_WAIT_MS, 10 s by default; a keeper starting takes about one). */
const connectWaitMs = (): number => Number(process.env.HARNESS_KEEPER_WAIT_MS || 10_000);
const HELLO_MS = 5000;
const SEND_RETRY_MS = 15_000;

export class KeeperUnavailable extends Error {
  constructor(why: string) { super(why); this.name = 'KeeperUnavailable'; }
}

/** The words the thread route answers when a message could not reach Alma's keeper (the page shows "Not sent"). */
export const NOT_SENT_WORDS = "Alma's keeper is not answering; the message was not sent";

type Listener = (ev: ThreadEvent) => void;
type InfoListener = (info: ThreadInfo) => void;
interface Pending { resolve: (v: unknown) => void; reject: (e: Error) => void; op: string; boot: string | undefined; retry: boolean; msg: ClientMsg & { t: 'call' } }

const ended = (t: TaskCard | undefined): t is TaskCard => !!t && (t.state === 'done' || t.state === 'failed');

/** A film's session as the keeper has it, mirrored: the same buffer with the keeper's emission numbers (so a page's
 *  stream that reconnects after a web restart gets only what it missed), the ThreadInfo and the state. */
export class RemoteAlma {
  readonly film: string;
  cwd: string;
  private buffer: ThreadEvent[] = [];
  private seqOf = new WeakMap<ThreadEvent, number>();
  private firstSeq = 0;
  private seq = 0;
  private hidden = new Set<string>();
  private st: SessionState = { busy: false, alive: false, midTurn: false, working: false };
  private lastInfo: ThreadInfo | undefined;
  private listeners = new Set<Listener>();
  private infoListeners = new Set<InfoListener>();
  /** Set from the keeper's hello: what happened after this moment happened while no web app was connected (news). */
  gapSince: number | undefined;
  known = false;

  constructor(film: string, private client: KeeperClient) {
    this.film = film;
    this.cwd = claudeConfig().filmRepo;
  }

  // ---- fed by the connection

  applySnap(s: Snapshot): void {
    const before = this.known ? { firstSeq: this.firstSeq, seq: this.seq } : undefined;
    this.cwd = s.cwd;
    this.buffer = [];
    this.seqOf = new WeakMap();
    for (const [n, ev] of s.events) { this.seqOf.set(ev, n); this.buffer.push(ev); }
    this.firstSeq = s.firstSeq;
    this.seq = s.seq;
    this.hidden = new Set(s.hidden);
    this.st = s.st;
    this.lastInfo = s.info;
    this.known = true;
    // a reconnect: what the open streams missed meanwhile (the same session: by number; a new keeper: its finals)
    const missed = !before ? [] : before.firstSeq === s.firstSeq
      ? this.buffer.filter((e) => (this.seqOf.get(e) ?? 0) > before.seq)
      : this.buffer.filter((e) => !(e.kind === 'assistant_text' && e.partial));
    for (const ev of missed) this.tell(ev);
    this.tellInfo();
  }
  applyEv(n: number, ev: ThreadEvent): void {
    if (ev.kind === 'hide') {
      // as AlmaSession.hide does before it emits the hide event
      const gone = new Set(ev.ids);
      for (const id of ev.ids) this.hidden.add(id);
      this.buffer = this.buffer.filter((e) => !(hideable(e) && gone.has(e.id)));
    }
    this.seqOf.set(ev, n);
    this.buffer.push(ev);
    if (this.buffer.length > MAX_BUFFER) this.buffer = trimBuffer(this.buffer);
    if (n > this.seq) this.seq = n;
    this.tell(ev);
  }
  applyInfo(info: ThreadInfo): void {
    this.lastInfo = info;
    this.tellInfo();
  }
  applySt(st: SessionState): void {
    const busyChanged = st.busy !== this.st.busy;
    this.st = st;
    if (busyChanged) this.tellInfo();
  }
  connectionChanged(): void {
    this.tellInfo();
  }
  private tell(ev: ThreadEvent): void {
    for (const fn of this.listeners) { try { fn(ev); } catch { /* a closed stream */ } }
  }
  private tellInfo(): void {
    const info = this.info();
    for (const fn of this.infoListeners) { try { fn(info); } catch { /* a closed stream */ } }
  }

  // ---- what the web app reads (the AlmaSession surface it used in process)

  /** Waits (up to HARNESS_KEEPER_WAIT_MS) for the keeper to have the film open; with no keeper answering, the session
   *  id on disk, so the history still shows. */
  async currentSessionId(): Promise<string | undefined> {
    try {
      await this.client.open(this.film);
    } catch {
      if (!this.st.sessionId) return (await getSession(this.film).catch(() => undefined))?.sessionId;
    }
    return this.st.sessionId;
  }
  get busy(): boolean { return this.st.busy; }
  get midTurn(): boolean { return this.st.midTurn; }
  get alive(): boolean { return this.st.alive; }
  info(): ThreadInfo {
    const base: ThreadInfo = this.lastInfo ?? { film: this.film, sessionId: this.st.sessionId, messageCount: 0, running: [] };
    return this.client.ready ? base : { ...base, keeper: 'reconnecting' };
  }
  /** The keeper's `open` with `fresh`; one from before it ignores that and sends no info, and what is known here stands,
   *  as it does with no keeper connected (the caller has waited for one: currentSessionId). */
  async freshInfo(): Promise<ThreadInfo> {
    if (!this.client.ready) return this.info();
    const r = (await this.client.call('open', this.film, { fresh: true }, true).catch(() => undefined)) as { info?: ThreadInfo } | undefined;
    if (r?.info) this.lastInfo = r.info;
    return this.info();
  }
  runningTasks(): TaskCard[] { return this.lastInfo?.running ?? []; }
  liveEvents(): ThreadEvent[] { return [...this.buffer]; }
  hiddenIds(): ReadonlySet<string> { return this.hidden; }
  currentSeq(): number { return this.seq; }
  seqFor(ev: ThreadEvent): number { return this.seqOf.get(ev) ?? 0; }
  eventsSince(seq: number): ThreadEvent[] | undefined {
    if (!(seq >= this.firstSeq && seq <= this.seq) || !this.firstSeq) return undefined;
    return this.buffer.filter((e) => (this.seqOf.get(e) ?? 0) > seq);
  }
  /** Once (the notify hub's first attach): the moment from which this session's events were not seen by any web app. */
  takeGap(): number | undefined {
    const g = this.gapSince;
    this.gapSince = undefined;
    return g;
  }
  subscribe(fn: Listener, onInfo?: InfoListener): () => void {
    this.listeners.add(fn);
    if (onInfo) this.infoListeners.add(onInfo);
    return () => { this.listeners.delete(fn); if (onInfo) this.infoListeners.delete(onInfo); };
  }

  // ---- what the web app changes (calls to the keeper)

  async send(text: string, context?: HarnessContext, key?: string): Promise<ThreadEvent> {
    const r = await this.client.send(this.film, text, context, key);
    if (r.info) this.lastInfo = r.info;
    return r.event;
  }
  async messageAt(id: string): Promise<'waiting' | 'out' | 'dropped' | undefined> {
    try {
      return ((await this.client.call('messageAt', this.film, { id })) ?? undefined) as 'waiting' | 'out' | 'dropped' | undefined;
    } catch (e) {
      // away for a moment: asked again. A keeper from before this question took the message, and that is all it can say
      return e instanceof KeeperUnavailable ? 'waiting' : 'out';
    }
  }
  interrupt(): Promise<{ ok: boolean; error?: string }> {
    return this.client.call('interrupt', this.film) as Promise<{ ok: boolean; error?: string }>;
  }
  async setModel(model: AlmaModel): Promise<{ ok: boolean; error?: string }> {
    const r = (await this.client.call('setModel', this.film, { model })) as { ok: boolean; error?: string; info?: ThreadInfo };
    if (r.info) this.lastInfo = r.info;
    return { ok: r.ok, ...(r.error ? { error: r.error } : {}) };
  }
  stopTask(id: string): Promise<{ ok: boolean; error?: string }> {
    return this.client.call('stopTask', this.film, { id }) as Promise<{ ok: boolean; error?: string }>;
  }
  messageTask(id: string, message: string): Promise<{ ok: boolean; error?: string; event?: ThreadEvent }> {
    return this.client.call('messageTask', this.film, { id, message }) as Promise<{ ok: boolean; error?: string; event?: ThreadEvent }>;
  }
  /** As AlmaSession.tellNext, in the keeper's session (the Alma it owns gets the note, once: the keeper keeps it). */
  tellNext(line: string, note: string): void {
    void this.client.call('tellNext', this.film, { line, note }).catch((e: unknown) => console.warn(`keeper: could not tell ${this.film}'s Alma a note: ${e instanceof Error ? e.message : String(e)}`));
  }
  /** As AlmaSession.tellNow, in the keeper's session. A keeper started before this op existed refuses it: the note then
   *  rides on her next message instead (tellNext), so it is never lost. */
  tellNow(line: string, note: string): void {
    void this.client.call('tellNow', this.film, { line, note }).catch((e: unknown) => {
      if (e instanceof Error && /unknown op/.test(e.message)) return this.tellNext(line, note);
      console.warn(`keeper: could not tell ${this.film}'s Alma a note: ${e instanceof Error ? e.message : String(e)}`);
    });
  }
  hide(ids: string[], resultId?: string): void {
    void this.client.call('hide', this.film, { ids, resultId }).catch(() => undefined);
  }
  /** The transcript shows some jobs ended that the live stream never reported: the keeper takes that over. */
  learnEnded(from: { get(id: string): TaskCard | undefined }): void {
    const cards = this.runningTasks().map((c) => from.get(c.id)).filter(ended);
    if (cards.length) void this.client.call('learnEnded', this.film, { cards }).catch(() => undefined);
  }
}

/** Builds the keeper's code into one file (one frozen copy, plain node), then starts it detached, in its own session
 *  and process group, with its output in the log and the web app's environment without its secrets. */
async function startKeeper(paths: KeeperPaths, mode: string, harnessDir: string): Promise<void> {
  const root = process.cwd();
  const esbuild = path.join(root, 'node_modules', '.bin', 'esbuild');
  const entry = path.join(root, 'src', 'server', 'keeper', 'main.ts');
  mkdirSync(paths.bundleDir, { recursive: true });
  const out = path.join(paths.bundleDir, 'keeper.cjs');
  const tmp = `${out}.${process.pid}-${randomUUID().slice(0, 8)}.tmp.cjs`;
  // The built app (docs/built-app.md): the keeper was bundled with the build, from the same commit as the pages, and
  // start-live.sh names it in HARNESS_KEEPER_BUNDLE; the source on disk may be newer than the build, so it is not used.
  const prebuilt = process.env.HARNESS_KEEPER_BUNDLE;
  if (prebuilt && existsSync(prebuilt)) {
    copyFileSync(prebuilt, tmp);
  } else {
    if (prebuilt) console.warn(`keeper: HARNESS_KEEPER_BUNDLE ${prebuilt} is missing; bundling the keeper from the source on disk`);
    await new Promise<void>((resolve, reject) => {
      execFile(esbuild, [entry, '--bundle', '--platform=node', '--format=cjs', '--target=node22', `--tsconfig=${path.join(root, 'tsconfig.json')}`, `--outfile=${tmp}`, '--log-level=error'],
        { cwd: root, env: childEnv(), timeout: 60_000 }, (err, _o, stderr) => (err ? reject(new Error(`could not build the keeper: ${String(stderr || err.message).slice(0, 500)}`)) : resolve()));
    });
  }
  renameSync(tmp, out);
  mkdirSync(path.dirname(paths.log), { recursive: true });
  const fd = openSync(paths.log, 'a');
  const env = childEnv();
  // NODE_ENV: next dev sets development and next start production; neither belongs in Alma's shell (an `npm install`
  // under production skips dev dependencies), so the keeper and its Almas get the same environment from either.
  for (const k of ['ANTHROPIC_API_KEY', 'ANTHROPIC_AUTH_TOKEN', 'NODE_OPTIONS', 'NODE_ENV', 'HARNESS_DIST', 'HARNESS_KEEPER_BUNDLE']) delete env[k];
  try {
    const child = spawn(process.execPath, [out, KEEPER_MARKER, harnessDir, mode], { cwd: root, detached: true, stdio: ['ignore', fd, fd], env });
    child.on('error', () => undefined);
    child.unref();
  } finally {
    closeSync(fd);
  }
}

/** `spawn: false` never starts a keeper; `watch: true` is a look from outside (keeper-ctl, a test), not a web app. */
export interface ClientOptions { spawn?: boolean; watch?: boolean }

export class KeeperClient {
  readonly identity: KeeperIdentity;
  readonly paths: KeeperPaths;
  private sock: net.Socket | null = null;
  private connecting: Promise<void> | null = null;
  private boot: string | undefined;
  private everConnected = false;
  private nextId = 1;
  private pending = new Map<number, Pending>();
  private opened = new Map<string, Promise<void>>();   // film → its open on the current boot
  private mirrors = new Map<string, RemoteAlma>();
  private lastSpawn = 0;
  private reconnectTimer: NodeJS.Timeout | null = null;
  private stopped = false;
  ready = false;
  lastError: string | undefined;
  keeperPid: number | undefined;

  constructor(private opts: ClientOptions = {}) {
    const cfg = claudeConfig();
    const mode = keeperMode();
    this.identity = { harnessDir: path.resolve(cfg.harnessDir), filmRepo: cfg.filmRepo, claudeBin: cfg.claudeBin, mode, protocol: PROTOCOL };
    this.paths = keeperPaths(cfg.harnessDir, mode);
  }

  mirror(film: string): RemoteAlma {
    let m = this.mirrors.get(film);
    if (!m) { m = new RemoteAlma(film, this); this.mirrors.set(film, m); }
    return m;
  }
  allMirrors(): RemoteAlma[] {
    return [...this.mirrors.values()];
  }

  /** Connects (starting a keeper when nothing listens), once at a time; resolves when the keeper said hello. */
  connect(): Promise<void> {
    if (this.ready) return Promise.resolve();
    this.connecting ??= this.connectNow().finally(() => { this.connecting = null; });
    return this.connecting;
  }

  /** Waits for a connection, up to `ms`. */
  private async whenReady(ms = connectWaitMs()): Promise<void> {
    if (this.ready) return;
    const t0 = Date.now();
    let last: unknown;
    while (Date.now() - t0 < ms && !this.stopped) {
      try { await withTimeout(this.connect(), Math.max(200, ms - (Date.now() - t0))); if (this.ready) return; } catch (e) { last = e; }
      await sleep(200);
    }
    throw new KeeperUnavailable(last instanceof Error ? last.message : this.lastError ?? 'no keeper');
  }

  private async connectNow(): Promise<void> {
    const sockPath = this.paths.socket;
    let sock: net.Socket;
    try {
      sock = await dial(sockPath);
    } catch (e) {
      const code = (e as NodeJS.ErrnoException).code;
      if ((code !== 'ENOENT' && code !== 'ECONNREFUSED') || this.opts.spawn === false) throw e;
      // a keeper this client started moments ago may still be coming up: give it that moment first
      const since = Date.now() - this.lastSpawn;
      let got: net.Socket | undefined;
      if (since < 3000) got = await dialUntil(sockPath, 3000 - since).catch(() => undefined);
      if (!got) {
        // nothing listens: start one (two web apps doing this at once end with one keeper: the lock)
        this.lastSpawn = Date.now();
        await startKeeper(this.paths, this.identity.mode, this.identity.harnessDir);
        got = await dialUntil(sockPath, 10_000);
      }
      sock = got;
    }
    let lock: KeeperLock | undefined;
    try { lock = JSON.parse(readFileSync(this.paths.lockFile, 'utf8')) as KeeperLock; } catch { lock = undefined; }
    if (!lock?.token) { sock.destroy(); throw new Error('the keeper has not written its lock yet'); }
    await new Promise<void>((resolve, reject) => {
      let said = false;
      const timer = setTimeout(() => { if (!said) { sock.destroy(); reject(new Error('the keeper on the socket did not answer')); } }, HELLO_MS);
      const read = lineReader((line) => {
        let msg: KeeperMsg;
        try { msg = JSON.parse(line) as KeeperMsg; } catch { return; }
        if (!said) {
          if (msg.t !== 'hello') return;
          said = true;
          clearTimeout(timer);
          if (!msg.ok) { this.lastError = msg.error; sock.destroy(); reject(new Error(msg.error)); return; }
          this.onHello(sock, msg);
          resolve();
          return;
        }
        this.onMessage(msg);
      });
      sock.on('data', (chunk: Buffer) => { if (!read(chunk)) sock.destroy(); });
      sock.on('error', () => undefined);
      sock.on('close', () => { if (!said) { clearTimeout(timer); reject(new Error('the keeper closed the connection')); } else this.onClose(sock); });
      sock.write(JSON.stringify({ t: 'hello', token: lock!.token, id: this.identity, pid: process.pid, ...(this.opts.watch ? { watch: true } : {}) } satisfies ClientMsg) + '\n');
    });
  }

  private onHello(sock: net.Socket, msg: Extract<KeeperMsg, { t: 'hello'; ok: true }>): void {
    const newBoot = this.boot !== msg.boot;
    if (newBoot) this.opened.clear();
    // the first connection of this web process: what the keeper did while no web app was connected is news
    if (!this.everConnected && msg.clientLeftAt) for (const m of this.mirrors.values()) m.gapSince = msg.clientLeftAt;
    this.gapSince = !this.everConnected ? msg.clientLeftAt : undefined;
    this.everConnected = true;
    this.boot = msg.boot;
    this.keeperPid = msg.pid;
    this.sock = sock;
    this.ready = true;
    this.lastError = undefined;
    sock.write(JSON.stringify({ t: 'sub' } satisfies ClientMsg) + '\n');
    // calls that were out when the connection dropped: a send goes again to the same keeper (its key makes it once)
    for (const [id, p] of this.pending) {
      if (!p.retry) continue;
      // the keeper said bye (it exited for a restart and read nothing after): not taken, so the new keeper takes it
      if (p.boot !== msg.boot && p.boot !== undefined && this.byeFrom === p.boot) p.boot = msg.boot;
      if (p.boot !== msg.boot) { this.pending.delete(id); p.reject(new KeeperUnavailable("Alma's keeper restarted before it answered; the message may not have been taken, so it was not sent again")); continue; }
      sock.write(JSON.stringify(p.msg) + '\n');
    }
    for (const m of this.mirrors.values()) m.connectionChanged();
  }
  private gapSince: number | undefined;
  /** The boot of a keeper that said bye: it read nothing after, so a call still out to it was never taken. */
  private byeFrom: string | undefined;

  private onMessage(msg: KeeperMsg): void {
    switch (msg.t) {
      case 'snap': {
        const m = this.mirror(msg.film);
        if (m.gapSince === undefined && this.gapSince !== undefined && !m.known) m.gapSince = this.gapSince;
        m.applySnap(msg.snap);
        return;
      }
      case 'ev': this.mirror(msg.film).applyEv(msg.seq, msg.ev); return;
      case 'info': this.mirror(msg.film).applyInfo(msg.info); return;
      case 'bye': this.byeFrom = this.boot; return;
      case 'st': this.mirror(msg.film).applySt(msg.st); return;
      case 'res': {
        const p = this.pending.get(msg.id);
        if (!p) return;
        this.pending.delete(msg.id);
        if (msg.ok) p.resolve(msg.value);
        else p.reject(Object.assign(new Error(msg.error ?? 'the keeper refused'), { code: msg.code }));
        return;
      }
      default: return;
    }
  }

  private onClose(sock: net.Socket): void {
    if (this.sock !== sock) return;
    this.sock = null;
    this.ready = false;
    // calls that cannot be made again fail now; sends wait for the same keeper to come back
    for (const [id, p] of this.pending) if (!p.retry) { this.pending.delete(id); p.reject(new KeeperUnavailable('the connection to the keeper was lost')); }
    for (const m of this.mirrors.values()) m.connectionChanged();
    this.scheduleReconnect(200);
  }

  private scheduleReconnect(ms: number): void {
    if (this.reconnectTimer || this.stopped) return;
    this.reconnectTimer = setTimeout(() => {
      this.reconnectTimer = null;
      this.connect().catch(() => this.scheduleReconnect(Math.min(ms * 2, 2000)));
    }, ms);
    this.reconnectTimer.unref?.();
  }

  /** Starts following the keeper (the web app's start); a failure is tried again in the background. */
  start(): void {
    this.connect().catch(() => this.scheduleReconnect(500));
  }
  /** Lets go of the connection (tests, the control script). */
  close(): void {
    this.stopped = true;
    if (this.reconnectTimer) clearTimeout(this.reconnectTimer);
    this.sock?.destroy();
  }

  async call(op: string, film?: string, args: Record<string, unknown> = {}, retry = false): Promise<unknown> {
    await this.whenReady();
    const id = this.nextId++;
    const msg = { t: 'call' as const, id, op, ...(film ? { film } : {}), args };
    return new Promise((resolve, reject) => {
      const p: Pending = { resolve, reject, op, boot: this.boot, retry, msg };
      this.pending.set(id, p);
      if (retry) {
        // a send whose connection dropped waits this long for the same keeper, then is reported not sent
        const t = setTimeout(() => { if (this.pending.delete(id)) reject(new KeeperUnavailable(NOT_SENT_WORDS)); }, SEND_RETRY_MS);
        t.unref?.();
      }
      // the connection dropped since whenReady: a send goes out on the next hello, anything else fails now
      if (this.sock) this.sock.write(JSON.stringify(msg) + '\n');
      else if (!retry) { this.pending.delete(id); reject(new KeeperUnavailable('the connection to the keeper was lost')); }
    });
  }

  /** The film is open in the keeper (its session loaded, its snapshot here), once per keeper boot. */
  async open(film: string): Promise<void> {
    await this.whenReady();
    const key = `${this.boot}:${film}`;
    let p = this.opened.get(key);
    if (!p) {
      p = this.call('open', film, {}, true).then(() => undefined);
      this.opened.set(key, p);
      p.catch(() => this.opened.delete(key));
    }
    await p;
  }

  /** A message for Alma: `key` makes it once however often it is tried (the page's own key, or one made here). */
  async send(film: string, text: string, context: HarnessContext | undefined, key: string = randomUUID()): Promise<{ event: ThreadEvent; info?: ThreadInfo }> {
    const t0 = Date.now();
    for (;;) {
      try {
        return (await this.call('send', film, { text, context, key }, true)) as { event: ThreadEvent; info?: ThreadInfo };
      } catch (e) {
        // a keeper closing for a restart did not take it: the next keeper does (closing her Almas can take a while)
        if ((e as { code?: string }).code === NOT_TAKEN) {
          if (Date.now() - t0 < SEND_RETRY_MS * 2) { await sleep(1000); continue; }
          throw new KeeperUnavailable(`${NOT_SENT_WORDS} (it is restarting and did not take it)`);
        }
        // every caller (the thread route, an answer, a pick, Done picking) shows these words to the user
        if (e instanceof KeeperUnavailable && !e.message.startsWith(NOT_SENT_WORDS)) throw new KeeperUnavailable(`${NOT_SENT_WORDS} (${e.message})`);
        throw e;
      }
    }
  }
}

function dial(sock: string): Promise<net.Socket> {
  return new Promise((resolve, reject) => {
    const s = net.connect(sock);
    const t = setTimeout(() => { s.destroy(); reject(Object.assign(new Error('connect timed out'), { code: 'ETIMEDOUT' })); }, 2000);
    s.once('connect', () => { clearTimeout(t); s.removeAllListeners('error'); resolve(s); });
    s.once('error', (e) => { clearTimeout(t); reject(e); });
  });
}
async function dialUntil(sock: string, ms: number): Promise<net.Socket> {
  const t0 = Date.now();
  for (;;) {
    try { return await dial(sock); } catch (e) { if (Date.now() - t0 > ms) throw e; }
    await sleep(150);
  }
}
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
function withTimeout<T>(p: Promise<T>, ms: number): Promise<T> {
  return new Promise((resolve, reject) => {
    const t = setTimeout(() => reject(new Error('timed out')), ms);
    p.then((v) => { clearTimeout(t); resolve(v); }, (e: unknown) => { clearTimeout(t); reject(e instanceof Error ? e : new Error(String(e))); });
  });
}

// one client per web process; a dev hot reload keeps it (and its mirrors, which the notify hub is attached to)
const CLIENT_VERSION = 1;
const g = globalThis as unknown as { __keeperClient?: { client: KeeperClient; version: number } };
export function keeperClient(): KeeperClient {
  const cur = g.__keeperClient;
  if (cur && cur.version === CLIENT_VERSION) {
    // a hot reload replaced the classes: the live objects take on the new methods
    if (!(cur.client instanceof KeeperClient)) Object.setPrototypeOf(cur.client, KeeperClient.prototype);
    for (const m of cur.client.allMirrors()) if (!(m instanceof RemoteAlma)) Object.setPrototypeOf(m, RemoteAlma.prototype);
    return cur.client;
  }
  const client = new KeeperClient();
  g.__keeperClient = { client, version: CLIENT_VERSION };
  return client;
}
