// A note is shown as words only when it is words: a file path ("the preview cast/C01-edda/C02-r1-3.mp3",
// "voices/cast/x.mp3", "/mnt/…") is an internal record, never shown to the user (the cast review).

/** True when the text holds a file path: a slash-separated name ending in a file type, or a text that starts as a path. */
export function isFilePath(s: string): boolean {
  const t = s.trim();
  return /^(~|\.{1,2})?\//.test(t) || /\S\/\S*\.[a-z0-9]{2,5}\b/i.test(t);
}

/** The note as words, or nothing when it is a file path or empty. */
export const wordsOnly = (s?: string): string | undefined => (s && s.trim() && !isFilePath(s) ? s : undefined);
