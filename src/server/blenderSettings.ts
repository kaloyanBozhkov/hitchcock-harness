// The Settings page's Blender row: Blender's version, whether the blender MCP server is set up (claude mcp get), whether
// the MCP for Blender add-on answers on its port, and Rhubarb Lip Sync's version. ./setup.sh sets all of it up
// (scripts/blender-setup.sh). Every fact has a time limit; the version, the server and Rhubarb are kept ten minutes
// (`fresh` reads them again: the row's Check button), the port is tried each time. The port is only connected to and
// closed, nothing is sent. No value of any setting is read: only names and versions are shown.
import { accessSync, constants, existsSync, readFileSync } from 'node:fs';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { mcpServer, run, type ServiceFact } from './settings';

const MAC_BLENDER = '/Applications/Blender.app/Contents/MacOS/Blender';
/** Where scripts/blender-setup.sh installs Rhubarb (the whole release folder: the program needs its res/ beside it). */
export const RHUBARB_HOME = path.join(os.homedir(), 'Library', 'Application Support', 'hitchcock-harness', 'rhubarb');
const KEEP_MS = 10 * 60_000;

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
const findBlender = (): string => {
  const set = process.env.BLENDER_BIN;
  return executable(set) ? set : existsSync(MAC_BLENDER) ? MAC_BLENDER : 'blender';
};
/** RHUBARB_BIN, else the one setup installed, else rhubarb on the PATH. */
const findRhubarb = (): string => {
  const set = process.env.RHUBARB_BIN;
  const home = path.join(RHUBARB_HOME, 'rhubarb');
  return executable(set) ? set : existsSync(home) ? home : 'rhubarb';
};

const gb = globalThis as unknown as { __harnessBlender?: Record<string, { at: number; v: unknown }> };
/** `read()`'s answer, kept ten minutes under `key` unless `fresh`. */
async function kept<T>(key: string, fresh: boolean, read: () => Promise<T>): Promise<T> {
  const hit = gb.__harnessBlender?.[key];
  if (!fresh && hit && Date.now() - hit.at < KEEP_MS) return hit.v as T;
  const v = await read();
  gb.__harnessBlender = { ...gb.__harnessBlender, [key]: { at: Date.now(), v } };
  return v;
}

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
