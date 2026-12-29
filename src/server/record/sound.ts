// What a recording that came up from the phone really is, asked of ffprobe and never of its name: one sound track and no
// picture, in mp4 (Safari) or webm (Chrome, Firefox), no longer and no larger than its page takes. ffprobe may read nothing but this
// file: a playlist dressed up as a recording is none of the kinds, and could open nothing. A talk also takes what was recorded elsewhere:
// mp3 and wav, by their first bytes, since ffprobe hears an mp3 in almost anything; and a cover is no video.
import { execFile } from 'node:child_process';
import { promises as fs } from 'node:fs';
import type { SoundKind } from '@/lib/talk';
import { childEnv } from '../childEnv';
import { FFPROBE } from '../media';
import { RecordRefused } from './sheet';

export interface Limits { bytes: number; seconds: number; /** Also mp3 and wav. */ any?: true; /** It is a file from elsewhere, and "record it again" helps nobody. */ file?: boolean }
/** A line's. The page stops by itself at 180 s; a moment more is the recorder's own ending. */
const LINE: Limits = { bytes: 20 * 1024 * 1024, seconds: 185 };

export interface Sound { ext: SoundKind; /** To the tenth. */ seconds: number }

/** ffprobe takes half a second for an hour. One that hangs is killed, and nobody waits for it any longer, whether it goes or not. */
const limitMs = (): number => Number(process.env.HARNESS_RECORD_PROBE_MS) || 20_000;

/** One line each: "format,"mov,mp4,m4a"", "stream,audio", "packet,59.98,0.02". */
const rows = (out: string, kind: string): string[] => out.split('\n').flatMap((l) => (l.startsWith(`${kind},`) ? [l.slice(kind.length + 1)] : []));

async function kindOf(file: string): Promise<'mp3' | 'wav' | undefined> {
  const fh = await fs.open(file, 'r');
  try {
    const { buffer: b } = await fh.read(Buffer.alloc(12), 0, 12, 0);
    if (b.toString('latin1', 0, 4) === 'RIFF' && b.toString('latin1', 8, 12) === 'WAVE') return 'wav';
    return b.toString('latin1', 0, 3) === 'ID3' || (b[0] === 0xff && (b[1] & 0xe6) === 0xe2) ? 'mp3' : undefined;
  } finally { await fh.close(); }
}

export async function soundOf(file: string, limits: Limits = LINE): Promise<Sound> {
  const shorter = limits.file ? 'Cut it in two, and add both.' : 'Record it again, shorter.';
  const st = await fs.lstat(file).catch(() => undefined);
  if (!st?.isFile()) throw new RecordRefused('it did not arrive.', 409);
  if (st.size > limits.bytes) throw new RecordRefused(`That recording is too large (${Math.round(limits.bytes / 1024 / 1024)} MB at most). ${shorter}`, 422, false, true);
  const kind = limits.any && await kindOf(file);
  const out = await new Promise<string | undefined>((resolve, reject) => {
    const blind = () => reject(new RecordRefused('your Mac could not look at it (ffprobe did not run).', 409));
    const late = setTimeout(blind, limitMs() + 1000);
    // the length is counted from its packets: a browser's webm does not say it, nor does a file that was cut. An hour takes half a second
    execFile(FFPROBE, ['-v', 'error', '-protocol_whitelist', 'file', '-format_whitelist', kind || 'mov,matroska', '-show_entries', 'format=format_name:stream=codec_type:stream_disposition=attached_pic:packet=pts_time,duration_time', '-of', 'csv', file],
      { env: childEnv(), timeout: limitMs(), killSignal: 'SIGKILL', maxBuffer: 16 << 20 }, (err, stdout) => {
        clearTimeout(late);
        // ffprobe that is not there, or was stopped, says nothing about the recording: it can be tried again
        if (err && (typeof err.code !== 'number' || err.killed)) { blind(); return; }
        resolve(err ? undefined : stdout);
      });
  });
  const kinds = rows(out ?? '', 'format')[0]?.replace(/"/g, '').split(',') ?? [];
  const streams = rows(out ?? '', 'stream').flatMap((s) => { const [type, cover] = s.split(','); return limits.any && cover === '1' ? [] : [type]; });
  const ext = kind || (kinds.includes('mp4') ? 'm4a' : kinds.includes('webm') ? 'webm' : undefined);
  if (!ext || streams.length !== 1 || streams[0] !== 'audio') {
    const what = !ext || !streams.length ? 'Your Mac can’t read that file. m4a, mp3 and wav work: in Voice Memos, tap Share, then Save to Files.'
      : streams.includes('video') ? 'That is a video. Add a sound recording: in Voice Memos, tap Share, then Save to Files.'
        : 'That recording has more than one track. Share it from Voice Memos in the normal way, not as Editable.';
    throw new RecordRefused(limits.file ? what : 'That is not a sound recording. Record it again.', 422, false, true);
  }
  const [from, to] = rows(out ?? '', 'packet').reduce(([a, b], row) => { const [t, d] = row.split(',').map(Number); return Number.isFinite(t) && row[0] !== ',' ? [Math.min(a, t), Math.max(b, t + (d || 0))] : [a, b]; }, [Infinity, -Infinity]);
  const seconds = to > from ? to - Math.max(0, from) : 0;
  if (seconds > limits.seconds) throw new RecordRefused(`That recording is longer than ${Math.floor(limits.seconds / 60)} minutes. ${shorter}`, 422, false, true);
  if (!(seconds > 0)) throw new RecordRefused(`There is no sound in that recording. ${limits.file ? 'Share it from Voice Memos again.' : 'Record it again.'}`, 422, false, true);
  return { ext, seconds: Math.round(seconds * 10) / 10 };
}
