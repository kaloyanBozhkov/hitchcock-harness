// The Settings page's Blender row: Blender's version, whether the blender MCP server is set up (claude mcp get), whether
// the MCP for Blender add-on answers on its port, and Rhubarb Lip Sync's version. ./setup.sh sets all of it up
// (scripts/blender-setup.sh). Every fact has a time limit; the version, the server and Rhubarb are kept ten minutes
// (`fresh` reads them again: the row's Check button), the port is tried each time. The port is only connected to and
// closed, nothing is sent. No value of any setting is read: only names and versions are shown.
// Beside it, the Blender runner row: whether the Mac's job runner (scripts/blender-runner/, #61) is installed and
// running, from its heartbeat file, and its last job, from the last line of its log. Nothing is run for it.
import { accessSync, constants, existsSync, promises as fs, readFileSync } from 'node:fs';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { kept, mcpServer, run } from './claudeStatus';
import { onPath } from './config';
import type { ServiceFact } from './settings';

const MAC_BLENDER = '/Applications/Blender.app/Contents/MacOS/Blender';
/** Where scripts/blender-setup.sh installs Rhubarb (the whole release folder: the program needs its res/ beside it). */
export const RHUBARB_HOME = path.join(os.homedir(), 'Library', 'Application Support', 'hitchcock-harness', 'rhubarb');

export interface BlenderDeps {
  /** the claude program and the studio folder, for `claude mcp get blender` */
  claudeBin: string;
  studio: string;
  /** read again rather than kept */
  fresh?: boolean;
  /** the programs, when given (the tests' stand-ins); else found as setup.sh and blender_run.py find them */
  blender?: string;
  rhubarb?: string;
  /** whether this is a Mac with Apple Silicon without Rosetta 2 (Rhubarb's macOS build is for Intel) */
  needsRosetta?: () => Promise<boolean>;
}

/** The job runner's LaunchAgent, written by scripts/blender-runner/install.sh. */
export const RUNNER_PLIST = path.join(os.homedir(), 'Library', 'LaunchAgents', 'com.hitchcock-harness.blender-runner.plist');
/** A heartbeat older than this is a runner that stopped (submit.py's limit too). */
const RUNNER_STALE_MS = 60_000;

/** The add-on's port: BLENDER_PORT (upstream's own name; set only if you changed the port in Blender), else 9876. */
export const addonPort = (): number => Number(process.env.BLENDER_PORT) || 9876;

const executable = (p: string | undefined): p is string => {
  if (!p) return false;
  try {
    accessSync(p, constants.X_OK);
    return true;
  } catch {
    return false;
  }
};
/** BLENDER_BIN, else the Mac's Blender.app, else blender on the PATH. */
export const findBlender = (): string => {
  const set = process.env.BLENDER_BIN;
  return executable(set) ? set : existsSync(MAC_BLENDER) ? MAC_BLENDER : 'blender';
};
/** Whether Blender is on this computer (nothing is run): the Workshop's page and menu item ask. */
export const blenderHere = (): boolean => { const b = findBlender(); return b !== 'blender' || onPath(b) !== b; };
/** RHUBARB_BIN, else the one setup installed, else rhubarb on the PATH. */
const findRhubarb = (): string => {
  const set = process.env.RHUBARB_BIN;
  const home = path.join(RHUBARB_HOME, 'rhubarb');
  return executable(set) ? set : existsSync(home) ? home : 'rhubarb';
};

/** Whether something listens on 127.0.0.1:`port` (1 s at most): connected, then closed at once, no byte sent. */
function listening(port: number): Promise<boolean> {
  return new Promise((resolve) => {
    const s = net.connect({ host: '127.0.0.1', port });
    const done = (v: boolean) => { s.destroy(); resolve(v); };
    s.setTimeout(1000, () => done(false));
    s.once('connect', () => done(true));
    s.once('error', () => done(false));
  });
}

const defaultNeedsRosetta = async (): Promise<boolean> =>
  process.platform === 'darwin' && os.arch() === 'arm64' && (await run('/usr/bin/arch', ['-x86_64', '/usr/bin/true'], 5000)) === undefined;

/** "Rhubarb 1.14.0", "Rhubarb 1.14.0, needs Rosetta 2" or "Rhubarb not found …". */
async function rhubarbPart(bin: string, needsRosetta: () => Promise<boolean>): Promise<string> {
  const out = await run(bin, ['--version'], 5000);
  const version = /\d+\.\d+\.\d+/.exec(out ?? '')?.[0];
  if (version) return `Rhubarb ${version}`;
  if (existsSync(bin) && (await needsRosetta())) {
    let setUp = '';
    try {
      setUp = ` ${readFileSync(path.join(path.dirname(bin), 'VERSION'), 'utf8').split(' ')[0].trim()}`;
    } catch {
      // not the one setup installed: no VERSION beside it
    }
    return `Rhubarb${setUp}, needs Rosetta 2`;
  }
  return 'Rhubarb not found (lip-sync falls back to open/close)';
}

/** The Blender row of Settings › Services. */
export async function blenderService(deps: BlenderDeps): Promise<ServiceFact> {
  const fresh = deps.fresh ?? false;
  const row = { name: 'Blender', how: 'Blender MCP', uses: 'Blender films: building scenes and characters (the add-on), lip-sync (Rhubarb)', link: 'https://github.com/ahujasid/mcp-for-blender' };
  const blender = deps.blender ?? findBlender();
  const version = await kept(`blender:${blender}`, fresh, async () => (await run(blender, ['--version'], 8000))?.trim().split('\n')[0] || undefined);
  if (!version) {
    return { ...row, state: 'missing', detail: process.platform === 'darwin'
      ? 'Blender not found: brew install --cask blender, then ./setup.sh'
      : 'Blender not found: https://www.blender.org/download/, then BLENDER_BIN in .env.local and ./setup.sh' };
  }
  const rhubarb = deps.rhubarb ?? findRhubarb();
  const port = addonPort();
  const [mcp, up, rh] = await Promise.all([
    mcpServer('blender', deps.claudeBin, deps.studio, fresh),
    listening(port),
    kept(`rhubarb:${rhubarb}`, fresh, () => rhubarbPart(rhubarb, deps.needsRosetta ?? defaultNeedsRosetta)),
  ]);
  const addon = up ? `add-on on port ${port}` : `open Blender: the add-on starts its server on port ${port} by itself (N panel → MCP for Blender → Start if not)`;
  if (mcp === 'missing') return { ...row, state: 'missing', detail: `${version} · the blender MCP server is not set up: run ./setup.sh again · ${rh}` };
  if (mcp === 'unknown') return { ...row, state: 'not checked', detail: `${version} · ${addon} · ${rh}` };
  return { ...row, state: up ? 'connected' : 'set up · add-on not running', detail: `${version} · ${addon} · ${rh}` };
}

interface RunnerJob { at?: string; id?: string; tool?: string | null; exit?: number | null; signal?: number | null; refused?: string; timed_out?: boolean; lost?: string }

/** "<id> (<tool>) · exit 0 · <when>", from one line of harness/blender-runner.log. */
function jobWords(j: RunnerJob): string {
  const end = j.refused ? 'refused' : j.timed_out ? 'timed out' : typeof j.exit === 'number' ? `exit ${j.exit}` : j.signal ? `signal ${j.signal}` : j.lost ? 'lost' : 'stopped';
  return `${j.id} (${j.tool ?? 'no tool'}) · ${end} · ${(j.at ?? '').replace('T', ' ')}`;
}

/** A regular file's last `bytes` and its mtime, opened without following a link (the sandbox writes harness/ too):
 *  undefined when it is missing, a link or anything but a regular file. */
async function readTail(file: string, bytes: number): Promise<{ text: string; mtimeMs: number } | undefined> {
  const fh = await fs.open(file, constants.O_RDONLY | constants.O_NOFOLLOW | constants.O_NONBLOCK).catch(() => undefined);
  if (!fh) return undefined;
  try {
    const st = await fh.stat();
    if (!st.isFile()) return undefined;
    const n = Math.min(bytes, st.size);
    const buf = Buffer.alloc(n);
    await fh.read(buf, 0, n, st.size - n);
    return { text: buf.toString('utf8'), mtimeMs: st.mtimeMs };
  } finally {
    await fh.close();
  }
}

/** The Blender runner row of Settings › Services: running (a heartbeat in the last minute), not running (installed, no
 *  heartbeat) or not installed. `plist` is the tests' own. */
export async function blenderRunnerService({ harnessDir, plist = RUNNER_PLIST }: { harnessDir: string; plist?: string }): Promise<ServiceFact> {
  const row = { name: 'Blender runner', how: 'launchd on this Mac', uses: 'Blender, Rhubarb and ffprobe jobs an agent in a sandbox sends (scripts/blender-runner/README.md)' };
  const beat = await readTail(path.join(harnessDir, 'blender-jobs', 'heartbeat'), 4096);
  if (!beat || Date.now() - beat.mtimeMs > RUNNER_STALE_MS) {
    if (!existsSync(plist)) return { ...row, state: 'not installed', detail: 'off: scripts/blender-runner/install.sh turns it on' };
    const since = beat ? `for ${Math.round((Date.now() - beat.mtimeMs) / 60_000)} min` : 'yet';
    return { ...row, state: 'not running', detail: `installed, but no heartbeat ${since}: see ~/Library/Logs/hitchcock-harness/blender-runner.out.log, or run scripts/blender-runner/install.sh again` };
  }
  // the log's last 4 KB: its last whole line (a half-written one reads as no job)
  const log = await readTail(path.join(harnessDir, 'blender-runner.log'), 4096);
  let last: RunnerJob | undefined;
  let now: string | undefined;
  try {
    last = log ? (JSON.parse(log.text.trim().split('\n').pop() ?? '') as RunnerJob) : undefined;
  } catch {
    last = undefined;
  }
  try {
    now = (JSON.parse(beat.text) as { job?: string | null }).job ?? undefined;
  } catch {
    now = undefined;
  }
  return { ...row, state: 'running', detail: [now && `running job ${now}`, last ? `last job ${jobWords(last)}` : 'no job yet'].filter(Boolean).join(' · ') };
}
