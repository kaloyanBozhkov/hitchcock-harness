// The film as the placing engine reads it. Pure: the parsing of the film's prompts, scene files, script and plan, so the
// app files a take that lands by what its scenes say. Nothing here reads a file; placeFilm.ts reads the folder and hands the text in.
//   - a prompt's SHOT sections (promptSections) and its quoted lines (quotes);
//   - a scene file's "### SHOT n: TITLE" sections with their spoken lines (sceneShots);
//   - the film's play order: the script's last "Play order:" sentence, else the working cut's order of scenes, else by id;
//   - each scene's places in the plan's numbering (its shots file, else its newest prompt's SHOT ids, else 1 … n) with
//     their planned text, lines and length (planOf), and the film's scenes in play order for the engine (filmScenesOf).
import { placeTag } from '@/components/shots/stands';
import type { PlacePlan } from './placeEngine';
import { cleanLines, type FilmScene, type Word } from './placeEngineV2';
import type { Hold } from './takeHolds';

export interface PromptShot { id?: string; title: string; text: string; lines: string[]; seconds?: number }

/** A prompt's SHOT sections: the id its heading gives ("4", "4A"), its heading's words, its text (cut to 700 characters),
 *  the quoted lines in it, and its length when the heading gives one (as tests/take-place/survey.ts). */
export function promptSections(text: string): PromptShot[] {
  const heads = [...text.matchAll(/^[ \t]*SHOT\b[ \t]*(\d+[A-Za-z]?)?([^\n]*)$/gm)];
  const out: PromptShot[] = [];
  heads.forEach((m, k) => {
    const from = m.index! + m[0].length;
    const to = k + 1 < heads.length ? heads[k + 1].index! : text.length;
    // the last section ends at the next heading in capitals that is not a cut ("DIALOGUE", "SOUND", "LINES, IN ORDER")
    let body = text.slice(from, to);
    const stop = /\n[ \t]*(?!HARD CUT|CUT TO|SMASH CUT)[A-Z][A-Z0-9 ,'’()&\/-]{3,}:?[ \t]*\n/.exec(body);
    if (stop && k + 1 === heads.length) body = body.slice(0, stop.index);
    const title = (m[2] ?? '').replace(/^[\s:.\-—]+/, '').trim();
    const br = /\(([^)]*)\)/.exec(m[2] ?? '')?.[1];
    const sec = br ? /(\d+(?:\.\d+)?)\s*s(?:ec(?:onds?)?)?\b/.exec(br)?.[1] : undefined;
    out.push({ ...(m[1] ? { id: m[1].toLowerCase() } : {}), title: title.slice(0, 160), text: body.trim().slice(0, 700), lines: quotes(body), ...(sec ? { seconds: Number(sec) } : {}) });
  });
  return out;
}
/** The quoted lines of a text ("…", “…”), three letters or more. */
export function quotes(text: string): string[] {
  const out: string[] = [];
  for (const m of text.matchAll(/["“]([^"”\n]{3,240})["”]/g)) if (/[a-z]{3}/i.test(m[1])) out.push(m[1].trim());
  return out;
}

export interface MomentLine { who: string; text: string }
export interface MomentShot { id: string; title: string; what: string; lines: MomentLine[]; seconds?: number }
export interface MomentScene { id: string; title: string; shots: MomentShot[] }

/** A scene file's SHOT sections: id, heading, what happens (its "In shot" bullets without the lines), the lines (as
 *  tests/take-place/moments.ts). */
export function sceneShots(text: string): MomentShot[] {
  const heads = [...text.matchAll(/^###\s*SHOT\s+(\d+[A-Za-z]?)\s*[:.\-—]?\s*([^\n]*)$/gm)];
  return heads.map((m, k) => {
    const from = m.index! + m[0].length;
    const next = text.slice(from).search(/^##\s/m);
    const to = k + 1 < heads.length ? heads[k + 1].index! : next >= 0 ? from + next : text.length;
    const body = text.slice(from, to);
    const lines: MomentLine[] = [];
    const what: string[] = [];
    const inShot = body.split(/^In shot:\s*$/m)[1] ?? '';
    for (const raw of inShot.split('\n')) {
      const b = raw.replace(/^\s*-\s*/, '').trim();
      if (!b || /^HARD CUT|^CUT TO|^SMASH CUT/i.test(b)) continue;
      const line = /^([A-Z][A-Z .'’-]{1,30})(?:\s*\([^)]*\))?\s*:\s*["“](.+?)["”]\s*$/.exec(b);
      if (line) lines.push({ who: line[1].trim(), text: line[2].trim() });
      else if (raw.trim().startsWith('-')) what.push(b.replace(/\[([A-Z_ ]+)\]/g, (_, x: string) => x.toLowerCase().replace(/_/g, ' ')));
    }
    const title = m[2].replace(/\(CAM FACING:[^)]*\)/i, '').replace(/\(PANELS?[^)]*\)/i, '').trim();
    return { id: m[1].toLowerCase(), title, what: what.join(' ').replace(/\s+/g, ' ').slice(0, 420), lines };
  });
}

/** The play order: the script's last "Play order:" sentence (two scenes or more), else the working cut's order of scenes,
 *  then every other scene by id. */
export function playOrder(script: string, ids: string[], cutOrder: string[]): string[] {
  const said = [...script.matchAll(/Play order:\s*([^.\n]+)/gi)].pop()?.[1];
  const fromScript = said ? (said.match(/S\d+[A-Za-z]?/g) ?? []).filter((s) => ids.includes(s)) : [];
  const base = fromScript.length >= 2 ? fromScript : cutOrder.filter((s) => ids.includes(s));
  const rest = ids.filter((s) => !base.includes(s)).sort((a, b) => a.localeCompare(b, undefined, { numeric: true }));
  return [...new Set([...base, ...rest])];
}

/** A generation of the film: its shots file's shots, its newest prompt's SHOT ids and sections. */
export interface LiveGen { name: string; scene: string; plan?: { id: string; t0?: number; t1?: number }[]; prompt?: string[]; newest?: { shots: PromptShot[]; lines: string[] } }
/** A take of the film as the engine needs it (placeFilm.ts reads it). `src` is "assets/films/<film>/…", `rel` under the
 *  film's folder. */
export interface LiveTake {
  src: string; rel: string; scene: string; name: string; gen: string; pickup: boolean;
  seconds: number; cuts: number[]; made: number; size: number; mtime: number;
  prompt?: { head: string; shots: PromptShot[]; lines: string[] };
  words?: Word[];
  /** When its transcript (stt.json) was written (ms), absent without one. */
  sttAt?: number;
  /** Its sent record's list of what it holds (takeHolds.ts), when there is one. */
  holds?: Hold[];
  /** Its sent record names a previz take it was made from. */
  fromPreviz?: boolean;
}
export interface LiveFilm { film: string; scenes: string[]; order: string[]; gens: LiveGen[]; takes: LiveTake[]; moments: MomentScene[] }

export const genOfSrc = (src: string): string => { const p = src.split('/'); const k = p.lastIndexOf('takes'); return k > 0 ? p[k - 1] : ''; };

/** A take's pieces between its cuts, 1, 2, 3 …. */
export const piecesOf = (t: { cuts: number[]; seconds: number }): { k: number; from: number; to: number }[] => {
  const b = [0, ...t.cuts, t.seconds];
  return b.slice(0, -1).map((from, k) => ({ k: k + 1, from, to: b[k + 1] }));
};
/** The words whose middle falls in a piece. */
export const wordsIn = (t: { words?: Word[] }, p: { from: number; to: number }): Word[] => (t.words ?? []).filter((w) => (w.s + w.e) / 2 >= p.from && (w.s + w.e) / 2 < p.to);

/** A scene's places as the plan names them: the base generation's shots file ids, else its newest prompt's SHOT ids,
 *  else 1 … the most pieces a base take has. */
export function planPlaces(f: LiveFilm, scene: string): string[] {
  const base = f.gens.find((g) => g.name === scene);
  let ids = base?.plan?.map((p) => placeTag(p.id));
  if (!ids?.length && base?.prompt?.length) ids = base.prompt.map(placeTag);
  if (!ids?.length) {
    const n = Math.max(0, ...f.takes.filter((t) => t.scene === scene && t.gen === scene).map((t) => t.cuts.length + 1));
    ids = Array.from({ length: n }, (_, i) => String(i + 1));
  }
  return ids;
}

/** Each place with its planned text, lines and length: the SHOT sections of the scene's first take's prompt (else the
 *  generation's newest prompt), by id, else in order; the length from the scene's shots file (as run.ts planOf). */
export function planOf(f: LiveFilm, scene: string): PlacePlan[] {
  const ids = planPlaces(f, scene);
  const base = f.gens.find((g) => g.name === scene);
  const first = f.takes.filter((t) => t.gen === scene && t.prompt?.shots.length).sort((a, b) => a.made - b.made)[0];
  const secs = first?.prompt?.shots ?? base?.newest?.shots ?? [];
  const byId = secs.every((s) => s.id) && secs.some((s) => ids.includes(placeTag(s.id!)));
  return ids.map((id, i) => {
    const s = byId ? secs.find((x) => placeTag(x.id!) === id) : secs.length === ids.length ? secs[i] : undefined;
    const p = base?.plan?.find((x) => placeTag(x.id) === id);
    const seconds = p?.t0 !== undefined && p?.t1 !== undefined ? p.t1 - p.t0 : s?.seconds;
    return { id, ...(s ? { title: s.title, text: s.text, lines: s.lines } : {}), ...(seconds ? { seconds } : {}) };
  });
}

/** The film for the engine: scenes in play order, each scene's places in the plan's numbering, with the scene file's
 *  lines where it has the shot (else the plan's, cleaned). */
export function filmScenesOf(f: LiveFilm): FilmScene[] {
  return f.order.filter((id) => f.scenes.includes(id)).map((id) => {
    const raw = planOf(f, id);
    const ms = f.moments.find((s) => s.id === id);
    const places: PlacePlan[] = raw.map((p) => {
      const sh = ms?.shots.find((x) => placeTag(x.id) === p.id);
      return sh ? { ...p, title: sh.title || p.title, text: p.text ?? sh.what, lines: sh.lines.map((l) => l.text) } : p;
    });
    return { id, title: ms?.title, places: ms?.shots.length ? places : cleanLines(places), v1Places: raw };
  });
}

