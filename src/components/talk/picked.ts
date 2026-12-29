// A recording made elsewhere, picked on the talk's page (#251): whether it can be one, as far as its name says, and its pieces, for the same
// way to the Mac that a recording takes (sending.ts bring). What it really is the Mac finds out (server/record/sound.ts).
import { PART_BYTES, type SoundKind } from '@/lib/talk';
import type { KeptPiece } from './kept';

const KINDS: Record<string, SoundKind> = { m4a: 'm4a', mp4: 'm4a', m4b: 'm4a', qta: 'm4a', webm: 'webm', mp3: 'mp3', wav: 'wav', wave: 'wav' };
const TYPES: [RegExp, SoundKind][] = [[/^audio\/(?:x-)?(?:m4a|mp4)/, 'm4a'], [/^audio\/webm/, 'webm'], [/^audio\/(?:x-)?(?:mpeg|mp3)/, 'mp3'], [/^audio\/(?:x-|vnd\.)?wave?$/, 'wav']];
/** What the picker offers. */
export const ACCEPT = 'audio/*,.m4a,.mp3,.wav';
const MB = 1024 * 1024;

/** Its kind, or what to do. A video that says so isn't sent first to be refused then. */
export function kindOf({ name, type, size }: Pick<File, 'name' | 'type' | 'size'>): { ext: SoundKind } | { error: string } {
  if (type.startsWith('video/')) return { error: 'That is a video. Add a sound recording: in Voice Memos, tap Share, then Save to Files.' };
  const ext = KINDS[/\.([a-z0-9]+)$/i.exec(name)?.[1].toLowerCase() ?? ''] ?? TYPES.find(([t]) => t.test(type))?.[1];
  if (!ext && !/\.[^.\s]+$/.test(name)) return { error: 'That file has no ending, so nobody can tell what it is. Give it its own in Files: .m4a, .mp3 or .wav.' };
  if (!ext) return { error: 'That file can’t be a part. m4a, mp3 and wav work: in Voice Memos, tap Share, then Save to Files.' };
  if (!size) return { error: 'There is nothing in that file. Save it from Voice Memos again.' };
  if (size > PART_BYTES) return { error: `That file has ${Math.ceil(size / MB)} MB, and a part can have ${PART_BYTES / MB} at most. Cut it in two, and add both.` };
  return { ext };
}

/** All of it, read now: a file that is only pointed at can be gone when its turn comes, or still lie in iCloud. */
export async function piecesOf(file: Blob, seconds: number): Promise<KeptPiece[]> {
  const starts = Array.from({ length: Math.ceil(file.size / MB) }, (_, i) => i * MB);
  return starts.reduce<Promise<KeptPiece[]>>(async (before, from) => {
    const pieces = await before;
    const bytes = await file.slice(from, from + MB).arrayBuffer();
    const upTo = (seconds * Math.min(from + MB, file.size)) / file.size;
    return [...pieces, { blob: new Blob([bytes], { type: file.type }), upTo, at: upTo }];
  }, Promise.resolve([]));
}
