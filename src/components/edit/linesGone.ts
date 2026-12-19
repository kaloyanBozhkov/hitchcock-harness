// The spoken lines a lay takes out of the film (a take laid whole in place of another can take a long speech out in
// one click, and nothing said so). After a lay (a whole take, one shot, a drag that replaces a clip, Alma's take tool) the lines of the cut
// before that the cut after no longer lets be heard, unless the picture that came in speaks them too (a retake of the
// same line), in a few words for the page's message line, the step's words and Alma's answer.
//   - A word is heard when a playing sound clip of a take (a `/takes/` file, on a sound track that is not music) plays
//     its middle; words are known by their take and their place in its word times (stt.json, the cut check's
//     `wordDirsOf`), so a word that only moved is never lost.
//   - A line is a run of heard words of one take, ended by a word ending a sentence or a pause of more than 0.8 s. It
//     leaves the film when more than half of its heard words are no longer heard anywhere.
//   - The words that came in (heard after, not before) are compared to it by the words, not by time: when they hold
//     70% of the line's words, the new picture speaks it too and it is not said.
//   - When a sound clip the lay took out or put in has no word times, nothing is said (never a guess).
// Pure: the caller hands the word times (cut-check-files.ts on the server, the page's words request).
import type { Timeline, TimelineClip, TimelineTrack } from '@/server/types';
import { wordDirsOf, type Word, type WordsOf } from '@/server/edit/cut-check';

export interface LineGone { text: string; at: number; dir: string }
export interface LinesGone { lines: LineGone[]; /** "“…”, “…”, “…” and 2 more" */ list: string;
  /** "3 lines leave the film: “…”, “…”, “…”" */ words: string; /** for the message line: words + " · ⌘Z brings them back" */ say: string }

const MUSIC = /music|score|song/i;
const PAUSE = 0.8;
const fileOf = (c: TimelineClip) => c.madeFrom ?? c.src ?? '';
const speedOf = (c: TimelineClip) => (c.speed && c.speed > 0 ? c.speed : 1);
const takeSound = (t: TimelineTrack, c: TimelineClip) => t.kind === 'audio' && !t.muted && !MUSIC.test(t.name) && !c.muted && !c.plan && !!c.src && c.out > c.in && /\/takes\//.test(fileOf(c));
const sig = (c: TimelineClip, fps: number) => `${fileOf(c)}|${Math.round(c.in * fps)}|${Math.round(c.out * fps)}|${speedOf(c)}`;
const norm = (w: string) => w.toLowerCase().replace(/[^\p{L}\p{N}']+/gu, '');

interface Heard { key: string; dir: string; i: number; w: Word; at: number }
/** The take sound clips of a cut that play (only the solo tracks when any is solo). */
function sounds(tl: Timeline): { t: TimelineTrack; c: TimelineClip }[] {
  const audio = tl.tracks.filter((t) => t.kind === 'audio' && !t.muted);
  const solo = audio.some((t) => t.solo);
  return audio.filter((t) => !solo || t.solo).flatMap((t) => t.clips.filter((c) => takeSound(t, c)).map((c) => ({ t, c })));
}
const wordsOfClip = (tl: Timeline, t: TimelineTrack, c: TimelineClip, wordsOf: WordsOf): { dir: string; words: Word[] } | undefined => {
  for (const d of wordDirsOf(tl, t, c)) { const w = wordsOf(d); if (w) return { dir: d, words: w }; }
  return undefined;
};
/** Every word the cut lets be heard, once, by its take and place, with its film time. */
function heard(tl: Timeline, wordsOf: WordsOf): Map<string, Heard> {
  const out = new Map<string, Heard>();
  for (const { t, c } of sounds(tl)) {
    const x = wordsOfClip(tl, t, c, wordsOf);
    if (!x) continue;
    x.words.forEach((w, i) => {
      const mid = (w.start + w.end) / 2;
      if (mid < c.in || mid > c.out) return;
      const key = `${x.dir}#${i}`;
      const at = c.at + (mid - c.in) / speedOf(c);
      const was = out.get(key);
      if (!was || at < was.at) out.set(key, { key, dir: x.dir, i, w, at });
    });
  }
  return out;
}

/** The take folders whose word times the comparison needs: those of the take sound clips one cut has and the other not. */
export function wordsNeeded(before: Timeline, after: Timeline): string[] {
  const fps = after.fps;
  const changed = changedSounds(before, after, fps);
  return [...new Set(changed.flatMap(({ tl, t, c }) => wordDirsOf(tl, t, c)))];
}
function changedSounds(before: Timeline, after: Timeline, fps: number): { tl: Timeline; t: TimelineTrack; c: TimelineClip }[] {
  const sb = sounds(before), sa = sounds(after);
  const count = (xs: { c: TimelineClip }[]) => { const m = new Map<string, number>(); for (const { c } of xs) m.set(sig(c, fps), (m.get(sig(c, fps)) ?? 0) + 1); return m; };
  const nb = count(sb), na = count(sa);
  return [
    ...sb.filter(({ c }) => (na.get(sig(c, fps)) ?? 0) < (nb.get(sig(c, fps)) ?? 0)).map((x) => ({ tl: before, ...x })),
    ...sa.filter(({ c }) => (nb.get(sig(c, fps)) ?? 0) < (na.get(sig(c, fps)) ?? 0)).map((x) => ({ tl: after, ...x })),
  ];
}

/** A line said short: in full up to 7 words, else its first 5 words and "…". */
export const lineShort = (text: string): string => {
  const w = text.split(/\s+/).filter(Boolean);
  return w.length <= 7 ? w.join(' ') : `${w.slice(0, 5).join(' ').replace(/[,;:]$/, '')}…`;
};

/** The lines the lay from `before` to `after` takes out of the film, or undefined: none, or word times missing. */
export function linesGone(before: Timeline, after: Timeline, wordsOf: WordsOf): LinesGone | undefined {
  const fps = after.fps;
  const changed = changedSounds(before, after, fps);
  if (!changed.length) return undefined;
  // a sound taken out or put in without word times: nothing is said
  if (changed.some(({ tl, t, c }) => !wordsOfClip(tl, t, c, wordsOf))) return undefined;
  const hb = heard(before, wordsOf), ha = heard(after, wordsOf);
  // the words that came in, as a bag
  const bag = new Map<string, number>();
  for (const [k, h] of ha) if (!hb.has(k)) { const n = norm(h.w.text); if (n) bag.set(n, (bag.get(n) ?? 0) + 1); }
  // the lines of the cut before, take by take in the order of their words
  const byDir = new Map<string, Heard[]>();
  for (const h of hb.values()) byDir.set(h.dir, [...(byDir.get(h.dir) ?? []), h]);
  const gone: LineGone[] = [];
  for (const [dir, hs] of byDir) {
    hs.sort((a, b) => a.i - b.i);
    const lines: Heard[][] = [];
    for (const h of hs) {
      const cur = lines[lines.length - 1];
      const prev = cur?.[cur.length - 1];
      if (!cur || !prev || h.i !== prev.i + 1 || /[.?!…]["”’)]*$/.test(prev.w.text) || h.w.start - prev.w.end > PAUSE) lines.push([h]);
      else cur.push(h);
    }
    for (const l of lines) {
      const lost = l.filter((h) => !ha.has(h.key)).length;
      if (lost * 2 <= l.length) continue;
      const toks = l.map((h) => norm(h.w.text)).filter(Boolean);
      if (!toks.length) continue;
      const left = new Map(bag);
      let met = 0;
      for (const k of toks) { const n = left.get(k) ?? 0; if (n > 0) { met++; left.set(k, n - 1); } }
      if (met / toks.length >= 0.7) continue;
      gone.push({ text: l.map((h) => h.w.text).join(' '), at: Math.min(...l.map((h) => h.at)), dir });
    }
  }
  if (!gone.length) return undefined;
  gone.sort((a, b) => a.at - b.at);
  const n = gone.length;
  const shown = gone.slice(0, 3).map((g) => `“${lineShort(g.text)}”`);
  const list = `${shown.join(', ')}${n > 3 ? ` and ${n - 3} more` : ''}`;
  const words = `${n} ${n === 1 ? 'line leaves' : 'lines leave'} the film: ${list}`;
  return { lines: gone, list, words, say: `${words} · ⌘Z brings ${n === 1 ? 'it' : 'them'} back` };
}
