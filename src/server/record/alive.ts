// Whether a tool of the studio that wrote down its process number still runs: it goes on when the app is stopped, and is found by it.
import os from 'node:os';

/** How long ago something began on this Mac, in ms; for ever, when that was before the Mac was last started. */
export const sinceStart = (at: string | undefined): number => { const ms = Date.now() - Date.parse(at ?? ''); return ms < os.uptime() * 1000 ? ms : Infinity; };
export const alive = (pid: number): boolean => { try { process.kill(pid, 0); return true; } catch (e) { return (e as NodeJS.ErrnoException).code === 'EPERM'; } };
