// A take's packing list: what a take not made shot for shot from its scene's plan holds, written
// by Alma at submission as the field `holds` of the take's sent record (`<take>/<G>-take<N>-sent.json`, see
// docs/take-holds.md). In the take's order, one entry per stretch: the scene, that scene's planned shot ids, the lines
// meant to be spoken in it, whether its shots are one unbroken shot, or a new moment the plan does not have. The placing
// engine (placeEngineV3.ts, placeEngineV4.ts) reads it as the starting fact and the words heard confirm or correct it. Pure: the parser
// takes the record's parsed JSON (or the bare list) and never throws; anything malformed reads as no list.

export interface Hold {
  /** The scene id ("S2"). */
  scene: string;
  /** That scene's planned shot ids as in its `<G>-shots.json` ("3", "7a"); empty for a new moment. */
  shots: string[];
  /** The words meant to be spoken in the stretch, in order (a "Name: " prefix is ignored when matching). */
  lines: string[];
  /** The listed shots are meant as one unbroken shot: divisions inside it are moment marks, never cuts. */
  continuous?: boolean;
  /** A moment not in the plan: what it is. */
  new?: string;
}

const isStr = (v: unknown): v is string => typeof v === 'string';

/** The list from a sent record (or the bare array): every entry checked; undefined when there is none or any entry is
 *  malformed (no scene; shots not a list of ids; neither shots nor `new`; lines not a list of strings). Unknown fields
 *  are ignored; shot ids given as numbers are read as their digits; ids are lower-cased and trimmed. */
export function readHolds(raw: unknown): Hold[] | undefined {
  const list = Array.isArray(raw) ? raw : raw && typeof raw === 'object' ? (raw as { holds?: unknown }).holds : undefined;
  if (!Array.isArray(list) || !list.length) return undefined;
  const out: Hold[] = [];
  for (const e of list) {
    if (!e || typeof e !== 'object' || Array.isArray(e)) return undefined;
    const r = e as Record<string, unknown>;
    const scene = isStr(r.scene) ? r.scene.trim() : '';
    if (!scene) return undefined;
    const rawShots = r.shots === undefined ? [] : r.shots;
    if (!Array.isArray(rawShots) || !rawShots.every((x) => isStr(x) || (typeof x === 'number' && Number.isFinite(x)))) return undefined;
    const shots = rawShots.map((x) => String(x).trim().toLowerCase()).filter(Boolean);
    const nw = isStr(r.new) && r.new.trim() ? r.new.trim() : undefined;
    if (!shots.length && !nw) return undefined;
    const rawLines = r.lines === undefined ? [] : r.lines;
    if (!Array.isArray(rawLines) || !rawLines.every(isStr)) return undefined;
    out.push({ scene, shots, lines: rawLines.map((l) => l.trim()).filter(Boolean), ...(r.continuous === true ? { continuous: true } : {}), ...(nw ? { new: nw } : {}) });
  }
  return out;
}

/** A listed line without its speaker ("Edda: Wait." → "Wait."). */
export const holdLine = (l: string): string => l.replace(/^\s*[\p{L}\p{N}][\p{L}\p{M}\p{N}_ .'’-]{0,60}:\s+/u, '');

/** How a list entry reads in a flag: "S2 shots 3–4 (one unbroken shot)", "a new moment in S3: the keeper turns". */
export function holdWords(h: Hold): string {
  if (!h.shots.length) return `a new moment in ${h.scene}${h.new ? `: ${h.new}` : ''}`;
  const s = h.shots.length === 1 ? `${h.scene} shot ${h.shots[0]}` : `${h.scene} shots ${h.shots[0]}–${h.shots[h.shots.length - 1]}`;
  return `${s}${h.continuous && h.shots.length > 1 ? ' (one unbroken shot)' : ''}`;
}
