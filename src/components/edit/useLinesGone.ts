// The page's side of linesGone.ts: the takes' word times asked of the server only for the takes a lay
// changed (GET /api/films/<film>/words?dirs=…, a few KB a take), kept for the page's life once found, and the lines
// the lay takes out of the film. Never in the way: no answer within 1.5 s, an error, or a take with no word times, and
// nothing is said.
'use client';
import { useCallback, useRef } from 'react';
import type { Timeline } from '@/server/types';
import type { Word } from '@/server/edit/cut-check';
import { linesGone, wordsNeeded, type LinesGone } from './linesGone';

export const WORDS_WAIT_MS = 1500;

export function useLinesGone(film: string): (before: Timeline | undefined, after: Timeline | undefined) => Promise<LinesGone | undefined> {
  const known = useRef(new Map<string, Word[]>());
  return useCallback(async (before, after) => {
    if (!before || !after) return undefined;
    try {
      const need = wordsNeeded(before, after);
      if (!need.length) return undefined;
      const miss = need.filter((d) => !known.current.has(d));
      if (miss.length) {
        const ctl = new AbortController();
        const t = setTimeout(() => ctl.abort(), WORDS_WAIT_MS);
        try {
          const r = await fetch(`/api/films/${encodeURIComponent(film)}/words?dirs=${encodeURIComponent(miss.join('|'))}`, { cache: 'no-store', signal: ctl.signal });
          if (!r.ok) return undefined;
          const j = (await r.json()) as { words?: Record<string, [number, number, string][] | null> };
          for (const d of miss) { const w = j.words?.[d]; if (w) known.current.set(d, w.map(([start, end, text]) => ({ start, end, text }))); }
        } finally { clearTimeout(t); }
      }
      return linesGone(before, after, (d) => known.current.get(d));
    } catch { return undefined; }
  }, [film]);
}
