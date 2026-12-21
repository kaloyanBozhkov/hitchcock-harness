// The one place the harness writes into a film folder or the library. Every write goes through a Writer:
// a copy never overwrites (a new pick takes the next version number), and each write is one line of
// harness/writes.log (when, what, where). A dry-run Writer records the same lines and touches nothing.
import { constants, promises as fs } from 'node:fs';
import path from 'node:path';
import { claudeConfig } from '../claude/config';

export interface WriteRecord {
  at: string;
  action: string;                 // "pick face C01 r2-7", "library save face"
  op: 'copy' | 'write' | 'append' | 'mkdir' | 'run';
  where: string;                  // shown path: assets/films/<film>/… or the library path
  from?: string;
  note?: string;
}

/** Turns an absolute path into the one shown to the user (assets/films/… inside the film repo). */
export type ShowPath = (abs: string) => string;

export class Writer {
  readonly records: WriteRecord[] = [];
  private made = new Set<string>();
  constructor(readonly action: string, readonly show: ShowPath, readonly dryRun = false, private logFile = path.join(claudeConfig().harnessDir, 'writes.log')) {}

  private async log(r: Omit<WriteRecord, 'at' | 'action'>): Promise<void> {
    const rec: WriteRecord = { at: new Date().toISOString(), action: this.action, ...r };
    this.records.push(rec);
    if (this.dryRun) return;
    const line = [rec.at, rec.action, rec.op, rec.where, rec.from ? `from ${rec.from}` : '', rec.note ?? ''].join('\t').replace(/\t+$/, '');
    await fs.mkdir(path.dirname(this.logFile), { recursive: true });
    await fs.appendFile(this.logFile, line + '\n');
  }

  async mkdir(dir: string): Promise<void> {
    if (this.made.has(dir) || (await isDir(dir))) return;
    this.made.add(dir);
    if (!this.dryRun) await fs.mkdir(dir, { recursive: true });
    await this.log({ op: 'mkdir', where: this.show(dir) });
  }

  /** Copies a file to a path that must not exist yet: a race loses, it never overwrites. The copy is made under a
   *  hidden temporary name beside it, then linked into place whole (link fails if the name exists), so a copy cut
   *  halfway (the server stopped, the drive pulled) never sits under the real name; at worst a
   *  `.<name>.harness-partial-<pid>` file is left. A file system without hard links gets the plain exclusive copy. */
  async copyNew(from: string, to: string, note?: string): Promise<void> {
    await this.mkdir(path.dirname(to));
    if (!this.dryRun) await copyWhole(from, to);
    await this.log({ op: 'copy', where: this.show(to), from: this.show(from), note });
  }

  /** Writes a new file; refuses an existing one. */
  async writeNew(to: string, text: string, note?: string): Promise<void> {
    await this.mkdir(path.dirname(to));
    if (!this.dryRun) await fs.writeFile(to, text, { flag: 'wx' });
    await this.log({ op: 'write', where: this.show(to), note });
  }

  /** Inserts text into a record file at a position the caller computed (the taste.md row). */
  async insertInto(file: string, before: string, inserted: string, after: string, note?: string): Promise<void> {
    if (!this.dryRun) await replaceLocked(file, before + after, before + inserted + after, this.show(file));
    await this.log({ op: 'append', where: this.show(file), note });
  }

  /** Replaces a record file whole (a library model's meta.json), once it still holds `before`: re-read, compared and
   *  written under its lock (replaceLocked). */
  async replaceWhole(file: string, before: string, text: string, note?: string): Promise<void> {
    if (!this.dryRun) await replaceLocked(file, before, text, this.show(file));
    await this.log({ op: 'write', where: this.show(file), note });
  }

  /** A file of the harness's own that the caller wrote itself (harness/answers.json): logged like the rest. */
  async wrote(where: string, note?: string): Promise<void> {
    await this.log({ op: 'write', where, note });
  }

  /** A script of the film flow that writes its own record files (pick.py and cast.json). */
  async ran(cmd: string, where: string, note?: string): Promise<void> {
    await this.log({ op: 'run', where, from: cmd, note });
  }
}

/** A write refused because the file changed, or another writer kept its lock: nothing was written. */
export class WriteRefused extends Error {}

/** `<file>.lock`: one writer of a record file at a time, the harness's or a studio tool's (studio/tools/blender/schema.py
 *  takes the same lock, with the same tries and the same stale age). */
const LOCK_TRIES = 20;
const LOCK_WAIT_MS = 50;
const LOCK_STALE_MS = 30000;

const age = (p: string): Promise<number | undefined> => fs.stat(p).then((st) => Date.now() - st.mtimeMs, () => undefined);

/** Takes a lock older than LOCK_STALE_MS (a writer that died) out of the way; true when the lock may be tried again at
 *  once. Only the waiter that makes `<lock>.takeover`, exclusively, may remove it, and only after looking at it again:
 *  so of two waiters only one takes a stale lock, and none removes a fresh one made meanwhile. As schema.py's _stale. */
async function takeStale(lock: string): Promise<boolean> {
  const was = await age(lock);
  if (was === undefined) return true;                      // let go of meanwhile
  if (was <= LOCK_STALE_MS) return false;
  const take = `${lock}.takeover`;
  try {
    await (await fs.open(take, 'wx')).close();
  } catch {
    if (((await age(take)) ?? 0) > LOCK_STALE_MS) await fs.rm(take, { force: true });   // a waiter that died taking over
    return false;
  }
  try {
    if (((await age(lock)) ?? 0) > LOCK_STALE_MS) await fs.rm(lock, { force: true });
  } finally {
    await fs.rm(take, { force: true });
  }
  return true;
}

async function withLock<T>(file: string, shown: string, run: () => Promise<T>): Promise<T> {
  const lock = `${file}.lock`;
  for (let i = 0; ; i++) {
    try {
      await (await fs.open(lock, 'wx')).close();
      break;
    } catch (e) {
      if ((e as NodeJS.ErrnoException).code !== 'EEXIST') throw e;
      if (i < LOCK_TRIES - 1 && (await takeStale(lock))) continue;
      if (i >= LOCK_TRIES - 1) throw new WriteRefused(`${shown} is being written by another writer (${path.basename(lock)}); nothing written, try again`);
      await new Promise((r) => setTimeout(r, LOCK_WAIT_MS));
    }
  }
  try {
    return await run();
  } finally {
    await fs.rm(lock, { force: true });
  }
}

/** Writes `text` to `file` whole, holding its lock, once the file still holds `expected`; the temporary file has a
 *  name of its own and never stays behind. */
async function replaceLocked(file: string, expected: string, text: string, shown: string): Promise<void> {
  await withLock(file, shown, async () => {
    // re-read and check nothing moved under us since the caller read it
    if ((await fs.readFile(file, 'utf8')) !== expected) throw new WriteRefused(`${shown} changed while the harness was writing to it; nothing written`);
    const tmp = `${file}.harness-tmp-${process.pid}-${Math.random().toString(36).slice(2)}`;
    try {
      await fs.writeFile(tmp, text, { flag: 'wx' });
      await fs.rename(tmp, file);
    } finally {
      await fs.rm(tmp, { force: true });
    }
  });
}

/** The temporary name copyWhole writes under, beside the target (hidden, and never a name a reader looks for). */
export const partialName = (to: string): string => path.join(path.dirname(to), `.${path.basename(to)}.harness-partial-${process.pid}`);

/** Copies `from` to `to` (which must not exist) so that `to` appears only once complete (see Writer.copyNew). */
export async function copyWhole(from: string, to: string): Promise<void> {
  // refused early, as before, when the name is taken: no temporary copy of a large file for nothing
  if (await fs.lstat(to).then(() => true, () => false)) {
    throw Object.assign(new Error(`EEXIST: file already exists, copyfile '${from}' -> '${to}'`), { code: 'EEXIST', path: to });
  }
  const tmp = partialName(to);
  await fs.rm(tmp, { force: true });
  try {
    await fs.copyFile(from, tmp, constants.COPYFILE_EXCL);
    try {
      await fs.link(tmp, to);
    } catch (e) {
      const code = (e as NodeJS.ErrnoException).code;
      if (code !== 'ENOTSUP' && code !== 'EPERM' && code !== 'EXDEV' && code !== 'ENOSYS') throw e;
      await fs.copyFile(from, to, constants.COPYFILE_EXCL);
    }
  } finally {
    await fs.rm(tmp, { force: true }).catch(() => undefined);
  }
}

export async function isDir(p: string): Promise<boolean> {
  try {
    return (await fs.stat(p)).isDirectory();
  } catch {
    return false;
  }
}

export async function isFile(p: string): Promise<boolean> {
  try {
    return (await fs.stat(p)).isFile();
  } catch {
    return false;
  }
}

/** The next free versioned name: "pick-face.png" → itself when free, else "pick-face-v2.png", "-v3"… */
export async function nextVersion(dir: string, base: string, ext: string, taken: Set<string> = new Set()): Promise<string> {
  const names = new Set([...(await fs.readdir(dir).catch(() => [] as string[])), ...taken]);
  if (!names.has(`${base}${ext}`)) return path.join(dir, `${base}${ext}`);
  let n = 2;
  for (const name of names) {
    const m = new RegExp(`^${base.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}-v(\\d+)${ext.replace('.', '\\.')}$`).exec(name);
    if (m) n = Math.max(n, Number(m[1]) + 1);
  }
  return path.join(dir, `${base}-v${n}${ext}`);
}
