// A full-size file there and complete (moved here from fullsize.ts so the scenes
// reader can tell a take's full-size job done by the same rule): not empty, not written to for SETTLE_MS
// (components/edit/fullsize.ts rested), and, for an MP4 or MOV, whole (mp4Whole). Read-only.
import { promises as fs } from 'node:fs';
import { rested } from '@/components/edit/fullsize';

/** An MP4 or MOV written to its end: its top-level boxes follow one another to exactly the file's size and one of them
 *  is the index (moov). A file still being written has no index yet (an encoder writes it last) or a last box that runs
 *  past the bytes there (a download). Reads a few box headers, once per size and time of the file. */
export async function mp4Whole(abs: string, size: number): Promise<boolean> {
  if (size < 16) return false;
  let fh: fs.FileHandle | undefined;
  try {
    fh = await fs.open(abs, 'r');
    const h = Buffer.alloc(16);
    let pos = 0, moov = false;
    for (let i = 0; i < 256 && pos < size; i++) {
      const { bytesRead } = await fh.read(h, 0, 16, pos);
      if (bytesRead < 8) return false;
      let len = h.readUInt32BE(0);
      const type = h.toString('latin1', 4, 8);
      if (len === 1) { if (bytesRead < 16) return false; len = Number(h.readBigUInt64BE(8)); }
      // 0 is "to the end of the file", the size an encoder leaves until it is done
      if (len < 8) return false;
      if (type === 'moov') moov = true;
      pos += len;
    }
    return pos === size && moov;
  } catch {
    return false;
  } finally {
    await fh?.close().catch(() => undefined);
  }
}
const wholeKept = new Map<string, { key: string; whole: boolean }>();
/** A full-size file there and complete (rested, and whole when it is an MP4 or MOV). */
export async function fileComplete(abs: string, now: number): Promise<boolean> {
  const st = await fs.stat(abs).catch(() => undefined);
  if (!st || !rested(st, now)) return false;
  if (!/\.(mp4|mov|m4v)$/i.test(abs)) return true;
  const key = `${st.size}:${st.mtimeMs}`;
  const kept = wholeKept.get(abs);
  if (kept?.key === key) return kept.whole;
  const whole = await mp4Whole(abs, st.size);
  wholeKept.set(abs, { key, whole });
  if (wholeKept.size > 2000) wholeKept.delete(wholeKept.keys().next().value!);
  return whole;
}
