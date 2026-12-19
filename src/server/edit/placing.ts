// The one seam to the placing engine. Everything in the app that files a take's pieces calls `placeTake` here, never an
// engine file: engine v4 (placeEngineV4.ts, built on versions 2 and 3, placeEngineV2.ts and placeEngineV3.ts), by the
// take's words and picture only. Pure: no file, no clock, no network.
//   placeTake      the engine on one take: where each piece goes;
//   recordPieces   the engine's answer as the record's pieces (placeRecord.ts), with `by`;
//   disagreements  where the engine would file a piece elsewhere than the take's hand record says, in a sentence.
import type { Placement } from './placeEngine';
import { plainOfV2, sceneOfQ, type FilmIn, type NewTakeV2, type PlaceOptionsV2, type PlaceResultV2, type Word } from './placeEngineV2';
import { encodeFeature } from './placeFeatures';
import type { PlacePiece } from './placeRecord';
import type { TakeIn } from './placeEngineV3';
import { placeTakeV4 } from './placeEngineV4';
import type { Hold } from './takeHolds';

/** The engine the records name. One engine in this app: v4 (placeEngineV4.ts). */
export type EngineName = 'v4';
export const ENGINES: EngineName[] = ['v4'];
export const ENGINE: EngineName = 'v4';

export interface PlaceOut { engine: EngineName; result: PlaceResultV2; how: string }
export interface PlaceOpts {
  options?: Partial<PlaceOptionsV2>;
  /** The take's whole length and all its word times, and its packing list (takeHolds.ts). */
  seconds?: number; words?: Word[]; holds?: Hold[];
  /** The film's takes already filed (every scene's reference is chosen among them). */
  takes?: TakeIn[];
}

/** Where each piece of the take goes in the film (see the head). */
export function placeTake(film: FilmIn, take: NewTakeV2, opts: PlaceOpts = {}): PlaceOut {
  const seconds = opts.seconds ?? take.pieces[take.pieces.length - 1]?.to ?? 0;
  // v4 reads the packing list itself
  const r = placeTakeV4({ ...film, takes: opts.takes ?? [] }, { ...take, seconds, ...(opts.words ? { words: opts.words } : {}), ...(opts.holds ? { holds: opts.holds } : {}) }, { v2: opts.options ?? {} });
  return { engine: ENGINE, result: { scene: r.scene, window: r.window, how: 'window', pieces: r.pieces }, how: r.how };
}

/** The scene a placement files a piece in: its first place's (a new moment: the place it comes after or before). */
const sceneOfAt = (p: Placement): string | undefined => (p.places[0] ? sceneOfQ(p.places[0]) : p.after ? sceneOfQ(p.after) : p.before ? sceneOfQ(p.before) : undefined);

/** The engine's answer as the record's pieces. */
export function recordPieces(r: PlaceResultV2, take: NewTakeV2, by: string): PlacePiece[] {
  return r.pieces.map((p, i) => {
    const piece = take.pieces[i];
    const placed = !p.unsure && (p.kind === 'one' || p.kind === 'span');
    const sc = placed ? sceneOfAt(p) : undefined;
    return {
      k: p.k, from: piece.from, to: piece.to,
      ...(sc ? { scene: sc } : {}),
      places: p.unsure ? [] : p.places, kind: p.kind,
      ...(p.after ? { after: p.after } : {}), ...(p.before ? { before: p.before } : {}),
      other: p.other, confidence: p.confidence,
      ...(p.unsure ? { unsure: [plainOfV2(p.unsure[0]), plainOfV2(p.unsure[1])] as [string, string], unsureAt: p.unsure } : {}),
      why: p.why, marks: p.marks, flags: p.flags, by,
      ...(piece.feature ? { feature: encodeFeature(piece.feature) } : {}),
    };
  });
}

/** What a hand record says of each piece: its places, qualified ("S2:3"); null for a piece it files nowhere. */
export type HandPlaces = (string[] | null)[];
const plain = (g: string) => `${sceneOfQ(g)} shot ${g.slice(g.indexOf(':') + 1)}`;
const plainList = (gs: string[]) => (gs.length > 1 ? `${plain(gs[0])} to ${plain(gs[gs.length - 1])}` : plain(gs[0]));

/** The pieces the engine files where the hand record does not (no place in common), each in a sentence: what the engine
 *  says and why, and what the record says, which is kept. Pieces the engine is not sure of, or files under no planned
 *  shot, are not compared. */
export function disagreements(pieces: PlacePiece[], hand: HandPlaces, kind: string): { k: number; says: string }[] {
  if (hand.length !== pieces.length) return [];
  const out: { k: number; says: string }[] = [];
  pieces.forEach((p, i) => {
    const h = hand[i];
    if (!p.places.length || p.unsure) return;
    if (h && h.some((g) => p.places.includes(g))) return;
    const said = h?.length ? plainList(h) : 'no planned shot';
    out.push({ k: p.k, says: `The place engine files this piece under ${plainList(p.places)} (${p.why.replace(/^[^:]*:\s*/, '')}); the ${kind} says ${said}, and the ${kind} is kept.` });
  });
  return out;
}
