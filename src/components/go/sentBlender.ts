// A Blender take's render in words, for the Sent panel's "Rendered with" block (SentPanel.tsx): the style and its
// version, the set, the lip-sync, each cast member's model version and rig, and the 1080p re-render. Pure and
// client-safe: the record is read on the server (server/films/read/sent.ts, SentRecord.blender);
// scripts/blender-read-test.ts checks the words.
import type { SentBlender } from '@/server/types';

/** studio/tools/blender/schema.py RIG_KINDS in words; a kind not here shows as written. */
const RIG_WORDS: Record<string, string> = { rigid_parts: 'rigid parts', auto_weights: 'auto weights', external: 'external rig', own: 'own rig' };

/** "Set L01-bakery" for "blender/sets/L01-bakery.blend"; a set id as written; null (rendered with no set) → "No set". */
const setWords = (set: string | null | undefined): string =>
  set === null ? 'No set' : set !== undefined ? `Set ${set.split('/').pop()!.replace(/\.blend$/i, '')}` : '';

/** "Style blocky v1", "Set L01-bakery" (or "No set"), "Lip-sync shapes · 2 cue files", "ANNA · C01 v3 · rigid parts", "1080p re-render". */
export function blenderLines(b: SentBlender): string[] {
  const cues = b.lipsync ? (b.lipsync.cues ? `${b.lipsync.cues} cue file${b.lipsync.cues === 1 ? '' : 's'}` : 'no cue files') : '';
  return [
    b.style ? `Style ${b.style.id}${b.style.version !== undefined ? ` v${b.style.version}` : ''}` : '',
    setWords(b.set),
    b.lipsync ? `Lip-sync ${b.lipsync.mode} · ${cues}` : '',
    ...b.cast.map((c) => [c.tag, c.cid ? `${c.cid}${c.version !== undefined ? ` v${c.version}` : ''}` : '', c.rig ? RIG_WORDS[c.rig] ?? c.rig : ''].filter(Boolean).join(' · ')),
    b.final ? '1080p re-render' : '',
  ].filter(Boolean);
}
