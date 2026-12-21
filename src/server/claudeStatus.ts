// The Settings page's time-limited reads of programs (settings.ts, blenderSettings.ts): one run of a program for its
// output, `claude mcp get <name>` for whether an MCP server is set up, and a ten-minute keep of such answers that a
// second ask while the first is running joins.
import { execFile } from 'node:child_process';
import { childEnv, claudeStatusEnv } from './childEnv';

const KEEP_MS = 10 * 60_000;

/** `cmd args`'s output, or undefined when it fails or runs past `ms`; with childEnv() unless `env` is given. */
export function run(cmd: string, args: string[], ms: number, env?: NodeJS.ProcessEnv): Promise<string | undefined> {
  return new Promise((resolve) => {
    execFile(cmd, args, { signal: AbortSignal.timeout(ms), maxBuffer: 1 << 20, env: env ?? childEnv() }, (err, stdout) => resolve(err ? undefined : String(stdout)));
  });
}

interface Kept { at: number; p: Promise<unknown>; done: boolean }
const gk = globalThis as unknown as { __harnessKept?: Record<string, Kept> };

/** `read()`'s answer under `key`, kept ten minutes from when it came; `fresh` reads it again. An ask while a read of the
 *  same key is running gets that read's answer, so two pages (or a page and its Check) start one program, not two. */
export function kept<T>(key: string, fresh: boolean, read: () => Promise<T>): Promise<T> {
  const store = (gk.__harnessKept ??= {});
  const hit = store[key];
  if (hit && (!hit.done || (!fresh && Date.now() - hit.at < KEEP_MS))) return hit.p as Promise<T>;
  const entry: Kept = { at: Date.now(), p: read(), done: false };
  const end = () => { entry.done = true; entry.at = Date.now(); };
  entry.p.then(end, () => { if (store[key] === entry) delete store[key]; });
  store[key] = entry;
  return entry.p as Promise<T>;
}

export type McpState = 'present' | 'missing' | 'unknown';

/** `claude mcp get <name>` in the studio folder (where Alma runs, so user, project and local scopes all count), kept ten
 *  minutes per server (`fresh` asks again), 15 s at most: whether the MCP server `name` (higgsfield, blender) is set up.
 *  Claude Code 2.1 says `No MCP server named "<name>"` when it is not; older ones said "No MCP server found". Nothing
 *  about the login or the server's settings is kept. */
export function mcpServer(name: string, bin: string, cwd: string, fresh = false): Promise<McpState> {
  return kept(`mcp:${name}`, fresh, () => new Promise<McpState>((resolve) => {
    execFile(bin, ['mcp', 'get', name], { cwd, env: claudeStatusEnv(), signal: AbortSignal.timeout(15_000), maxBuffer: 1 << 20 }, (err, stdout, stderr) => {
      const text = `${stdout}${stderr}`;
      if (!err && text.toLowerCase().includes(name)) return resolve('present');
      if (/no mcp server (found|named)|not found/i.test(text)) return resolve('missing');
      resolve('unknown');
    });
  }));
}
