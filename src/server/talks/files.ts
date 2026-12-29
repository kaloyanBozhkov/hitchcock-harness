// The one way into a talk's folder. Two rules hold for every file in there, read or written:
//  - no link is followed. The folder can be written from outside the app (the director's sandbox), and the app reads with the owner's
//    rights: a link to another place is refused, not served, emptied or written through;
//  - a file is there whole or not at all, whatever stops the app or the Mac: written under another name, forced to disk, then given its
//    own. Only a recording on its way grows in place, and its length says how much of it is there.
// turbopackIgnore: these are places on the disk at run time, and the build is not to look for them in the project (it stops at a link of the
// studio's Python).
import { constants, promises as fs } from 'node:fs';
import type { FileHandle } from 'node:fs/promises';
import path from 'node:path';

/** A refusal, in words for the page; `have`, `stale` and `saved` as src/lib/talk.ts TalkError has them. */
export class TalkRefused extends Error {
  constructor(message: string, readonly status: 400 | 404 | 409 | 410 | 413 | 422 | 507, readonly more: { have?: number; stale?: true; saved?: true } = {}) { super(message); }
}

/** What a kill leaves of a file that was being written: this module's, and Writer.copyNew's. */
const HALF = /^\.(?:half-[a-z0-9]+|.*\.harness-partial-\d+)$/;
const code = (e: unknown): string | undefined => (e as NodeJS.ErrnoException).code;
const linked = (rel: string) => new TalkRefused(`${rel} in this talk is a link to another place, and that is not followed. What you recorded is safe on your Mac.`, 422);

/** Whether the folder a file is in is the talk's own; false when it is not there. */
async function folderOf(dir: string, rel: string): Promise<boolean> {
  const steps = path.dirname(rel).split(path.sep).filter((s) => s !== '.');
  for (let i = 1; i <= steps.length; i++) {
    const at = steps.slice(0, i).join(path.sep);
    const st = await fs.lstat(path.join(/*turbopackIgnore: true*/ dir, at)).catch(() => undefined);
    if (!st) return false;
    if (!st.isDirectory()) throw linked(at);
  }
  return true;
}

/** `rel` is a name this app made, never one from a request. A folder can be swapped for a link after the look at it: so what was opened is
 *  held against what stands at the real place in the talk, before a byte is read or written. */
async function open(dir: string, rel: string, flags: number): Promise<FileHandle> {
  await folderOf(dir, rel);
  let fh: FileHandle;
  try { fh = await fs.open(path.join(/*turbopackIgnore: true*/ dir, rel), flags | constants.O_NOFOLLOW | constants.O_NONBLOCK, 0o644); }
  catch (e) { throw code(e) === 'ELOOP' ? linked(rel) : e; }
  try {
    const place = path.join(/*turbopackIgnore: true*/ await fs.realpath(dir), rel);
    const [is, there, real] = await Promise.all([fh.stat(), fs.lstat(place).catch(() => undefined), fs.realpath(place).catch(() => undefined)]);
    if (!is.isFile() || real !== place || there?.ino !== is.ino || there.dev !== is.dev) throw linked(rel);
    return fh;
  } catch (e) { await fh.close(); throw e; }
}

/** What a file holds; undefined when it is not there. */
export async function read(dir: string, rel: string): Promise<Buffer | undefined> {
  let fh: FileHandle;
  try { fh = await open(dir, rel, constants.O_RDONLY); } catch (e) { if (code(e) === 'ENOENT') return undefined; throw e; }
  try { return await fh.readFile(); } finally { await fh.close(); }
}
export const readText = async (dir: string, rel: string): Promise<string | undefined> => (await read(dir, rel))?.toString('utf8');

/** A file's size, its last change, and whether it has a second name; undefined when it is not there. */
export async function statOf(dir: string, rel: string): Promise<{ size: number; mtimeMs: number; nlink: number } | undefined> {
  if (!(await folderOf(dir, rel))) return undefined;
  const st = await fs.lstat(path.join(/*turbopackIgnore: true*/ dir, rel)).catch(() => undefined);
  if (st && !st.isFile()) throw linked(rel);
  return st;
}

export async function namesIn(dir: string, folder: string): Promise<string[]> {
  if (!(await folderOf(dir, path.join(/*turbopackIgnore: true*/ folder, 'x')))) return [];
  return fs.readdir(path.join(/*turbopackIgnore: true*/ dir, folder));
}

/** A name in a folder is on the disk once the folder is. */
async function settle(abs: string): Promise<void> {
  const fh = await fs.open(abs, 'r');
  try { await fh.sync(); } catch { /* a disk that has no such thing */ } finally { await fh.close(); }
}

/** Makes a folder in the talk's; the one it is in is there. */
export async function folder(dir: string, rel: string): Promise<void> {
  if (await folderOf(dir, path.join(/*turbopackIgnore: true*/ rel, 'x'))) return;
  await fs.mkdir(path.join(/*turbopackIgnore: true*/ dir, rel)).catch((e: unknown) => { if (code(e) !== 'EEXIST') throw e; });
  await settle(path.dirname(path.join(/*turbopackIgnore: true*/ dir, rel)));
}

/** `fill` writes it under another name; then it gets its own, in the place of the one before, or (`fresh`) only where there is none
 *  (EEXIST). */
async function whole(dir: string, rel: string, fill: (fh: FileHandle) => Promise<void>, fresh = false): Promise<void> {
  const half = path.join(/*turbopackIgnore: true*/ path.dirname(rel), `.half-${Math.random().toString(36).slice(2)}`);
  const [from, to] = [path.join(/*turbopackIgnore: true*/ dir, half), path.join(/*turbopackIgnore: true*/ dir, rel)];
  try {
    const fh = await open(dir, half, constants.O_WRONLY | constants.O_CREAT | constants.O_EXCL);
    try { await fill(fh); await fh.sync(); } finally { await fh.close(); }
    // a link has the name or fails; where a disk has none, the look before it has to do
    if (!fresh) await fs.rename(from, to);
    else try { await fs.link(from, to); } catch (e) {
      if (code(e) === 'EEXIST' || (await fs.lstat(to).catch(() => undefined))) throw Object.assign(new Error(`${rel} is there`), { code: 'EEXIST' });
      await fs.rename(from, to);
    }
    await settle(path.dirname(to));
  } finally { await fs.rm(from, { force: true }); }
}
export const write = (dir: string, rel: string, data: string | Uint8Array, fresh = false): Promise<void> => whole(dir, rel, (fh) => fh.writeFile(data), fresh);

/** The first bytes of these files one after the other, up to `bytes`, as a new file. */
export const joined = (dir: string, from: string[], rel: string, bytes = Infinity, fresh = true): Promise<void> => whole(dir, rel, async (fh) => {
  let left = bytes;
  const buf = Buffer.alloc(1 << 20);
  for (const f of from) {
    const src = await open(dir, f, constants.O_RDONLY);
    try {
      for (;;) {
        const { bytesRead } = await src.read(buf, 0, Math.min(buf.length, left));
        if (!bytesRead) break;
        await fh.writeFile(buf.subarray(0, bytesRead));
        left -= bytesRead;
      }
    } finally { await src.close(); }
  }
}, fresh);

/** A second name for a file that stays as it is, on the disk before this returns: no copy, where the disk can do that. EEXIST when the
 *  name is taken. */
export async function named(dir: string, from: string, to: string): Promise<void> {
  await folderOf(dir, to);
  const fh = await open(dir, from, constants.O_RDONLY);
  try { await fh.sync(); } finally { await fh.close(); }
  try { await fs.link(path.join(/*turbopackIgnore: true*/ dir, from), path.join(/*turbopackIgnore: true*/ dir, to)); } catch (e) {
    if (code(e) === 'EEXIST') throw e;
    await joined(dir, [from], to);
    return;
  }
  await settle(path.dirname(path.join(/*turbopackIgnore: true*/ dir, to)));
}

/** Puts bytes at the end of a file, which is made when it is not there, and has them on the disk. */
export async function append(dir: string, rel: string, bytes: Uint8Array): Promise<void> {
  // under a second name it is a recording that is kept, which never changes: from here on this one is a file of its own
  if (((await statOf(dir, rel))?.nlink ?? 1) > 1) await joined(dir, [rel], rel, Infinity, false);
  const fh = await open(dir, rel, constants.O_WRONLY | constants.O_CREAT | constants.O_APPEND);
  try { await fh.writeFile(bytes); await fh.datasync(); } finally { await fh.close(); }
}

/** Another name for a file; EEXIST when that is taken. */
export async function rename(dir: string, from: string, to: string): Promise<void> {
  if (await statOf(dir, to)) throw Object.assign(new Error(`${to} is there`), { code: 'EEXIST' });
  await folderOf(dir, from);
  await fs.rename(path.join(/*turbopackIgnore: true*/ dir, from), path.join(/*turbopackIgnore: true*/ dir, to));
  await settle(path.dirname(path.join(/*turbopackIgnore: true*/ dir, to)));
}

export async function remove(dir: string, rel: string): Promise<void> {
  if (await folderOf(dir, rel)) await fs.rm(path.join(/*turbopackIgnore: true*/ dir, rel), { force: true });
}

/** Where a file really is, for whoever opens it by its path: in this talk, by no link. Undefined when it is not there. */
export async function realOf(dir: string, rel: string): Promise<string | undefined> {
  if (!(await statOf(dir, rel))) return undefined;
  const [home, real] = await Promise.all([fs.realpath(dir), fs.realpath(path.join(/*turbopackIgnore: true*/ dir, rel))]);
  if (real !== path.join(/*turbopackIgnore: true*/ home, rel)) throw linked(rel);
  return real;
}

/** Whether `b` holds what the files of `a` hold one after the other. */
export async function same(dir: string, a: string[], b: string): Promise<boolean> {
  const sizes = await Promise.all([...a, b].map(async (f) => (await statOf(dir, f))?.size));
  const whole_ = sizes.pop();
  if (whole_ === undefined || sizes.some((s) => s === undefined) || sizes.reduce<number>((n, s) => n + s!, 0) !== whole_) return false;
  const all = await Promise.all([...a, b].map((f) => read(dir, f)));
  const last = all.pop()!;
  return Buffer.concat(all.map((x) => x!)).equals(last);
}

/** Takes away what a kill left half written; nothing is written that long. */
export async function tidy(dir: string): Promise<void> {
  for (const f of ['.', '.incoming', '.incoming/aside', 'recordings', 'inbox']) {
    // a bad inbox is no reason to leave the rest
    for (const name of await namesIn(dir, f).catch((e: unknown) => { if (f === 'inbox') return []; throw e; })) {
      if (!HALF.test(name)) continue;
      const st = await fs.lstat(path.join(/*turbopackIgnore: true*/ dir, f, name)).catch(() => undefined);
      if (st?.isFile() && Date.now() - st.mtimeMs > 10 * 60_000) await fs.rm(path.join(/*turbopackIgnore: true*/ dir, f, name), { force: true });
    }
  }
}
