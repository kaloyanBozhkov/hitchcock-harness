// The cheap picture features of a piece of a take (the take-place engine, placeEngine.ts): three frames of
// the piece, each an 8 × 8 colour thumbnail and a 4 × 4 × 4 colour histogram, made by ffmpeg on this Mac (32 × 32 frames,
// six a second). They say whether two pieces show the same set-up (the same framing, the same colours), which is what
// tells which shot of a scene a piece of a new take is. Pure: encoding, decoding and the likeness of two pieces.

export interface FrameFeature { thumb: number[]; hist: number[] }
export interface PieceFeature { frames: FrameFeature[] }

const B64 = typeof Buffer !== 'undefined';
const toB64 = (a: number[]): string => (B64 ? Buffer.from(Uint8Array.from(a)).toString('base64') : btoa(String.fromCharCode(...a)));
const fromB64 = (s: string): number[] => (B64 ? [...Buffer.from(s, 'base64')] : [...atob(s)].map((c) => c.charCodeAt(0)));

/** One string a piece: each frame's 192 thumbnail bytes then its 64 histogram bytes. */
export function encodeFeature(f: PieceFeature): string {
  return toB64(f.frames.flatMap((x) => [...x.thumb, ...x.hist]));
}
export function decodeFeature(s: string): PieceFeature {
  const b = fromB64(s);
  const frames: FrameFeature[] = [];
  for (let o = 0; o + 256 <= b.length; o += 256) frames.push({ thumb: b.slice(o, o + 192), hist: b.slice(o + 192, o + 256) });
  return { frames };
}

/** Two thumbnails' likeness, 0 to 1: one minus their mean difference per cell after each is moved to its own mean
 *  brightness (so a lamp coming up does not make two set-ups differ), scaled so 40 levels apart is 0. */
function thumbLike(a: number[], b: number[]): number {
  const ma = a.reduce((s, x) => s + x, 0) / a.length, mb = b.reduce((s, x) => s + x, 0) / b.length;
  let d = 0;
  for (let i = 0; i < a.length; i++) d += Math.abs((a[i] - ma) - (b[i] - mb));
  return Math.max(0, 1 - d / a.length / 40);
}
/** Two histograms' intersection, 0 to 1. */
function histLike(a: number[], b: number[]): number {
  let s = 0, ta = 0, tb = 0;
  for (let i = 0; i < a.length; i++) { s += Math.min(a[i], b[i]); ta += a[i]; tb += b[i]; }
  return ta && tb ? s / Math.max(ta, tb) : 0;
}

/** How alike two pieces look, 0 to 1: of every pair of their frames, the best of the thumbnails' and the histograms'
 *  likeness averaged (a piece that moves still matches the other at its nearest moment). */
export function pictureLike(a: PieceFeature | undefined, b: PieceFeature | undefined): number | undefined {
  if (!a?.frames.length || !b?.frames.length) return undefined;
  let best = 0;
  for (const x of a.frames) for (const y of b.frames) {
    const v = 0.6 * thumbLike(x.thumb, y.thumb) + 0.4 * histLike(x.hist, y.hist);
    if (v > best) best = v;
  }
  return best;
}

/** For each frame of `a`, its best likeness to any frame of `b` (a continuous piece over several set-ups matches each
 *  set-up at its own moments). */
export function frameLikes(a: PieceFeature | undefined, b: PieceFeature | undefined): number[] | undefined {
  if (!a?.frames.length || !b?.frames.length) return undefined;
  return a.frames.map((x) => Math.max(...b.frames.map((y) => 0.6 * thumbLike(x.thumb, y.thumb) + 0.4 * histLike(x.hist, y.hist))));
}
