// What a recording that came up from the phone really is, asked of ffprobe and never of its name: one sound track and no
// picture, in mp4 (Safari) or webm (Chrome, Firefox), at most 3 minutes and 20 MB. ffprobe may read nothing but this file:
// a playlist dressed up as a recording is not one of the two kinds, and could open nothing.
import { execFile } from 'node:child_process';
import { promises as fs } from 'node:fs';
import { childEnv } from '../childEnv';
import { FFPROBE } from '../media';
import { RecordRefused } from './sheet';

export const MAX_BYTES = 20 * 1024 * 1024;
/** The page stops by itself at 180 s; a moment more is the recorder's own ending. */
export const MAX_SECONDS = 185;

export interface Sound { ext: 'm4a' | 'webm'; /** To the tenth. */ seconds: number }

interface Probed { format?: { format_name?: string }; streams?: { codec_type?: string }[]; packets?: { pts_time?: string; duration_time?: string }[] }

export async function soundOf(file: string): Promise<Sound> {
  const st = await fs.lstat(file).catch(() => undefined);
  if (!st?.isFile()) throw new RecordRefused('it did not arrive.', 409);
  if (st.size > MAX_BYTES) throw new RecordRefused('That recording is too large (20 MB at most). Record it again, shorter.', 422, false, true);
  const out = await new Promise<Probed | undefined>((resolve, reject) => {
    // the length is counted from its packets: a browser's webm does not say it
    execFile(FFPROBE, ['-v', 'error', '-protocol_whitelist', 'file', '-format_whitelist', 'mov,matroska', '-show_entries', 'format=format_name:stream=codec_type:packet=pts_time,duration_time', '-of', 'json', file],
      { env: childEnv(), timeout: 20_000, maxBuffer: 16 << 20 }, (err, stdout) => {
        // ffprobe that is not there, or was stopped, says nothing about the recording: it can be tried again
        if (err && (typeof err.code !== 'number' || err.killed)) { reject(new RecordRefused('your Mac could not look at it (ffprobe did not run).', 409)); return; }
        try { resolve(err ? undefined : JSON.parse(stdout) as Probed); } catch { resolve(undefined); }
      });
  });
  const kinds = out?.format?.format_name?.split(',') ?? [];
  const ext = kinds.includes('mp4') ? 'm4a' : kinds.includes('webm') ? 'webm' : undefined;
  if (!ext || out?.streams?.length !== 1 || out.streams[0].codec_type !== 'audio') throw new RecordRefused('That is not a sound recording. Record it again.', 422, false, true);
  const at = (out.packets ?? []).map((p) => [Number(p.pts_time), Number(p.duration_time) || 0]).filter(([t]) => Number.isFinite(t));
  const seconds = at.length ? Math.max(...at.map(([t, d]) => t + d)) - Math.max(0, Math.min(...at.map(([t]) => t))) : 0;
  if (seconds > MAX_SECONDS) throw new RecordRefused('That recording is longer than 3 minutes. Record it again, shorter.', 422, false, true);
  if (!(seconds > 0)) throw new RecordRefused('There is no sound in that recording. Record it again.', 422, false, true);
  return { ext, seconds: Math.round(seconds * 10) / 10 };
}
