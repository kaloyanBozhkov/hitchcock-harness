// The keeper's local connection (docs/keeper.md): where its socket and its files are, and the messages on it.
// Shared by the keeper (main.ts) and the web app's client (client.ts). No Next.js, no side effects on import.
import { createHash } from 'node:crypto';
import os from 'node:os';
import path from 'node:path';
import { StringDecoder } from 'node:string_decoder';
import type { ThreadEvent, ThreadInfo } from '../types';

export const PROTOCOL = 1;
/** On the keeper's command line, so a pid can be proven to be a keeper of this folder (with the folder after it). */
export const KEEPER_MARKER = 'hitchcock-harness-keeper';

export type KeeperMode = 'live' | 'dryrun';

export function keeperMode(env: NodeJS.ProcessEnv = process.env): KeeperMode {
  return env.HARNESS_ALMA_DRYRUN === '1' ? 'dryrun' : 'live';
}

/** HARNESS_KEEPER=1, and not a sample server (MOCK=…: the sample thread routes never reach an Alma). */
export function keeperOn(env: NodeJS.ProcessEnv = process.env): boolean {
  return env.HARNESS_KEEPER === '1' && !env.MOCK;
}

export interface KeeperPaths {
  dir: string;
  socket: string;
  lockFile: string;
  liveFile: string;
  bundleDir: string;
  log: string;
}

/** Everything is keyed by the harness data folder and the mode: a builder's sample server (its own folder, a dry run)
 *  never finds the real keeper's socket. */
export function keeperPaths(harnessDir: string, mode: KeeperMode, env: NodeJS.ProcessEnv = process.env): KeeperPaths {
  const dir = path.resolve(harnessDir);
  const suffix = mode === 'dryrun' ? '-dryrun' : '';
  const hash = createHash('sha256').update(`${dir}\n${mode}`).digest('hex').slice(0, 8);
  const live = dir === path.resolve(/*turbopackIgnore: true*/ process.cwd(), 'harness') && mode === 'live';
  // a dry run (a test, a sample server, the build's smoke check) logs into its own data folder, which goes with it:
  // never a stray file in the real logs folder
  const log = env.HARNESS_KEEPER_LOG || (mode === 'dryrun' ? path.join(dir, 'keeper-dryrun.log')
    : path.join(os.homedir(), 'Library', 'Logs', 'hitchcock-harness', live ? 'keeper.log' : `keeper-${hash}.log`));
  return {
    dir,
    socket: path.join(dir, `keeper${suffix}.sock`),
    lockFile: path.join(dir, `keeper${suffix}.json`),
    liveFile: path.join(dir, `keeper${suffix}-live.json`),
    bundleDir: path.join(dir, 'keeper'),
    log,
  };
}

/** keeper.json: who holds the socket. Mode 600. */
export interface KeeperLock { pid: number; startedAt: string; boot: string; token: string; socket: string; at: string }

/** What both sides must agree on before anything else is said. */
export interface KeeperIdentity { harnessDir: string; filmRepo: string; claudeBin: string; mode: KeeperMode; protocol: number }

/** The state of a session a client reads synchronously (AlmaSession.state()). */
export interface SessionState { busy: boolean; alive: boolean; midTurn: boolean; sessionId?: string; working: boolean }

export interface Snapshot { cwd: string; firstSeq: number; seq: number; events: [number, ThreadEvent][]; hidden: string[]; st: SessionState; info: ThreadInfo }

export type ClientMsg =
  | { t: 'hello'; token: string; id: KeeperIdentity; pid: number; watch?: boolean }
  | { t: 'sub' }
  | { t: 'call'; id: number; op: string; film?: string; args?: Record<string, unknown> };

export type KeeperMsg =
  | { t: 'hello'; ok: true; pid: number; boot: string; startedAt: string; clientLeftAt?: number; restartPending: boolean }
  | { t: 'hello'; ok: false; error: string }
  | { t: 'snap'; film: string; snap: Snapshot }
  | { t: 'ev'; film: string; seq: number; ev: ThreadEvent }
  | { t: 'info'; film: string; info: ThreadInfo }
  | { t: 'st'; film: string; st: SessionState }
  | { t: 'res'; id: number; ok: boolean; value?: unknown; error?: string; code?: string }
  /** The keeper's last line before it exits for a restart: it reads nothing after it, so no call still out was taken. */
  | { t: 'bye' };

/** A send the keeper did not take: safe to send again to the next keeper. Only older keepers say it
 *  (they refused sends while closing for a restart); a keeper now takes the send and calls the closing off. */
export const NOT_TAKEN = 'not-taken';

/** Splits a stream of bytes into lines; a line over `max` bytes ends the connection (`onTooLong`). */
export function lineReader(onLine: (line: string) => void, max = 256 << 20): (chunk: Buffer) => boolean {
  const decoder = new StringDecoder('utf8');
  let parts: string[] = [];
  let size = 0;
  return (chunk: Buffer): boolean => {
    let text = decoder.write(chunk);
    let i: number;
    // only the new text is searched for line ends: a snapshot line of megabytes arrives in many chunks
    while ((i = text.indexOf('\n')) >= 0) {
      parts.push(text.slice(0, i));
      const line = parts.join('');
      parts = [];
      size = 0;
      text = text.slice(i + 1);
      if (line.trim()) onLine(line);
    }
    if (text) { parts.push(text); size += text.length; }
    return size <= max;
  };
}
