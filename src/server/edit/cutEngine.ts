// The engine for the cuts inside a take, learned and measured on a bench of several hundred real takes. Used by the app
// for every take that lands (shots.ts queue); takes stored before keep their cuts until `npm run take-cut:recut -- --film <slug> --write` (src/server/edit/recut.ts).
//
// What it does, on ffmpeg and Node alone:
//  1. one ffmpeg decode of the take to 64 × 64 colour frames (and one to 32 × 56 grey, for the dissolves);
//  2. for each frame, how much its picture differs from the frame before once both are brought to the same brightness
//     and contrast (zmad): a light coming up, a flash or a fade changes brightness and leaves the picture; a new shot
//     changes the picture;
//  3. a cut is a frame whose change stands out from the take's own movement around it (RATIO times the median of the
//     frames within 12 on each side, its nearest two left out) and from both its neighbours (ISO times the larger), so a
//     whip pan or a fight, which change every frame, is no cut and a cut inside them still is;
//  4. a change spread over two frames (the model's one-frame blend between shots) is one cut, on its second frame;
//  5. a frame that comes back to the frame before it one frame later (a one-frame flash) is no cut;
//  6. a take with fewer shots than its plan gets its strongest weaker candidates and dissolves added until the count
//     fits, as the app does today (cutChoose.ts); a take with more keeps every cut. The bench found this worth keeping
//     (it finds the fades and soft cuts) though plans often ask for more shots than the model made.
// Steps 2 to 5 are one learned score (WEIGHTS, fitted on the bench's tune films and checked on films held out); the
// hand-set rules it replaced are kept behind `learned: false` for comparison.
// The cut is the first frame of the new shot; its time is that frame's own time in the file (pts).
import { execFile } from 'node:child_process';
import { dissolves, type Added, type TakePlan } from './cutChoose';
import { FFMPEG } from './probe';
import { childEnv } from '../childEnv';

export interface EngineMeasures {
  fps: number; n: number; seconds: number; t: number[];
  mad: number[]; mad2: number[]; zmad: number[]; hist: number[]; lum: number[]; dis: Added[];
}

/** The weights of the learned score (fitted on a bench of real takes): a frame is a
 *  cut when the weighted sum of its features plus the bias reaches THRESHOLD. Its features, in this order. */
export const WEIGHTS = { logRz: 0.5845, logIsozAfter: 0.4349, logIsozBefore: 0.5663, logRm: 0.4895, logIsomAfter: 0.3198, logIsomBefore: 0.4655, hist: 4.4361, z: 2.903, logMad: 0.9672, back: -1.9399, light: 0.6307, peak: 0.5757 };
export const BIAS = -7.8713;
export const THRESHOLD = 1.0;

/** A frame worth scoring: some change of picture, brightness or colour. */
const worth = (m: EngineMeasures, i: number) => m.zmad[i] >= 0.15 || m.mad[i] >= 8 || m.hist[i] >= 0.1;

/** The learned score of frame i (its features). */
export function scoreAt(m: EngineMeasures, i: number): number {
  const n = m.n, z = m.zmad, a = m.mad;
  const wz: number[] = [], wa: number[] = [];
  for (let j = Math.max(1, i - 12); j <= Math.min(n - 1, i + 12); j++) if (j < i - 2 || j > i + 2) { wz.push(z[j]); wa.push(a[j]); }
  const bz = median(wz), ba = median(wa);
  const zn = i + 1 < n ? z[i + 1] : 0, an = i + 1 < n ? a[i + 1] : 0, zp = z[i - 1], ap = a[i - 1];
  const back = i + 1 < n ? m.mad2[i + 1] / (Math.max(a[i], an) + 1) : 1;
  const light = Math.abs(m.lum[i] - m.lum[i - 1]) / (a[i] + 1);
  const peak = z[i] >= zp && z[i] >= zn ? 1 : 0;
  const W = WEIGHTS;
  return BIAS + W.logRz * Math.log(z[i] / (bz + 0.02) + 0.01) + W.logIsozAfter * Math.log(z[i] / (zn + 0.02) + 0.01) + W.logIsozBefore * Math.log(z[i] / (zp + 0.02) + 0.01)
    + W.logRm * Math.log(a[i] / (ba + 0.5) + 0.01) + W.logIsomAfter * Math.log(a[i] / (an + 0.5) + 0.01) + W.logIsomBefore * Math.log(a[i] / (ap + 0.5) + 0.01)
    + W.hist * m.hist[i] + W.z * z[i] + W.logMad * Math.log(a[i] + 1) + W.back * back + W.light * light + W.peak * peak;
}

export interface CutEngineOptions {
  learned: boolean;         // the learned score (default); false: the hand-set rules below
  ratio: number;            // the change over the median change around it
  iso: number;              // the change over the larger of its two neighbours
  minZ: number;             // the least brightness-free change a cut may have
  pairRatio: number;        // the same for a change spread over two frames
  pairIso: number;
  flash: number;            // a frame back within this share of the change one frame later is a flash
  minGap: number;           // frames: no two cuts nearer (the stronger stays)
  dissolveStrength: number; // the least strength of a dissolve taken without a plan (cutChoose.ts strength); 0: none
  usePlan: boolean;         // fill a take short of its plan from the weaker candidates (as the app does today; on)
}

export const DEFAULTS: CutEngineOptions = { learned: true, ratio: 4, iso: 2, minZ: 0.3, pairRatio: 6, pairIso: 3, flash: 0.35, minGap: 3, dissolveStrength: 0, usePlan: true };

const r4 = (x: number) => Math.round(x * 1e4) / 1e4;
function median(xs: number[]): number {
  if (!xs.length) return 0;
  const a = [...xs].sort((x, y) => x - y), h = a.length >> 1;
  return a.length % 2 ? a[h] : (a[h - 1] + a[h]) / 2;
}

/** The per-frame measures from 64 × 64 rgb24 frames (and the 32 × 56 grey ones for the dissolves). */
export function measuresOf(rgb: Uint8Array, grey: Uint8Array | undefined, t: number[], fps: number, seconds: number): EngineMeasures {
  const PX = 64 * 64;
  const n = Math.min(t.length, Math.floor(rgb.length / (PX * 3)), grey ? Math.floor(grey.length / (32 * 56)) : Infinity);
  const Y = new Float32Array(n * PX), H = new Float32Array(n * 64);
  for (let i = 0; i < n; i++) {
    for (let k = 0; k < PX; k++) {
      const o = (i * PX + k) * 3, r = rgb[o], g = rgb[o + 1], b = rgb[o + 2];
      Y[i * PX + k] = 0.299 * r + 0.587 * g + 0.114 * b;
      H[i * 64 + (r >> 6) * 16 + (g >> 6) * 4 + (b >> 6)] += 1 / PX;
    }
  }
  const mean = new Float32Array(n), sd = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    let a = 0, b = 0;
    for (let k = 0; k < PX; k++) { const v = Y[i * PX + k]; a += v; b += v * v; }
    mean[i] = a / PX; sd[i] = Math.sqrt(Math.max(0, b / PX - mean[i] * mean[i])) + 4;
  }
  const diff = (i: number, j: number) => { let s = 0; for (let k = 0; k < PX; k++) s += Math.abs(Y[i * PX + k] - Y[j * PX + k]); return s / PX; };
  const mad = new Array<number>(n).fill(0), mad2 = new Array<number>(n).fill(0), hist = new Array<number>(n).fill(0), zmad = new Array<number>(n).fill(0);
  for (let i = 1; i < n; i++) {
    mad[i] = r4(diff(i, i - 1));
    mad2[i] = r4(i >= 2 ? diff(i, i - 2) : mad[i]);
    let h = 0; for (let k = 0; k < 64; k++) h += Math.abs(H[i * 64 + k] - H[(i - 1) * 64 + k]);
    hist[i] = r4(h / 2);
    let z = 0; for (let k = 0; k < PX; k++) z += Math.abs((Y[i * PX + k] - mean[i]) / sd[i] - (Y[(i - 1) * PX + k] - mean[i - 1]) / sd[i - 1]);
    zmad[i] = r4(z / PX);
  }
  const dis = grey ? dissolves({ w: 32, h: 56, data: grey.subarray(0, n * 32 * 56) }, t.slice(0, n)) : [];
  return { fps, n, seconds, t: t.slice(0, n), mad, mad2, zmad, hist, lum: Array.from(mean, r4), dis };
}

export interface EngineCuts { frames: number[]; times: number[]; kinds: string[] }

/** Where the take cuts, from its measures (pure). */
export function cutsFromMeasures(m: EngineMeasures, plan: TakePlan | undefined, o: CutEngineOptions = DEFAULTS): EngineCuts {
  const n = m.n, z = m.zmad;
  const bg = (i: number, skip: number) => {
    const w: number[] = [];
    for (let j = Math.max(1, i - 12); j <= Math.min(n - 1, i + 12); j++) if (j < i - skip || j > i + skip) w.push(z[j]);
    return median(w);
  };
  const found: { f: number; v: number; kind: string }[] = [];
  if (o.learned) for (let i = 1; i < n; i++) { if (worth(m, i)) { const v = scoreAt(m, i); if (v >= THRESHOLD) found.push({ f: i, v, kind: 'cut' }); } }
  for (let i = 1; i < n && !o.learned; i++) {
    const zi = z[i];
    if (zi < o.minZ) continue;
    const near = Math.max(z[i - 1] ?? 0, z[i + 1] ?? 0);
    const ratio = zi / (bg(i, 2) + 0.02), iso = zi / (near + 0.02);
    // a one-frame flash: the frame after is back to the frame before
    const back = i + 1 < n && m.mad2[i + 1] < o.flash * Math.max(m.mad[i], m.mad[i + 1]) && m.mad[i + 1] > 0.5 * m.mad[i];
    if (ratio >= o.ratio && iso >= o.iso && !back) { found.push({ f: i, v: ratio, kind: 'cut' }); continue; }
    // a change spread over frames i and i+1 (a one-frame blend): one cut, on i+1
    if (i + 1 < n && z[i + 1] >= o.minZ * 0.5) {
      const pair = zi + z[i + 1], lo = Math.min(zi, z[i + 1]);
      const pr = pair / (bg(i, 3) + 0.02), pi = pair / (Math.max(z[i - 1] ?? 0, z[i + 2] ?? 0) + 0.02);
      if (pr >= o.pairRatio && pi >= o.pairIso && lo >= 0.25 * pair && !back) found.push({ f: i + 1, v: pr / 2, kind: 'blend' });
    }
  }
  if (o.dissolveStrength > 0) for (const d of m.dis) if (d.strength >= o.dissolveStrength) found.push({ f: Math.round(d.t * m.fps), v: d.strength, kind: 'dissolve' });
  // the stronger of two within minGap frames
  found.sort((a, b) => b.v - a.v);
  const keep: typeof found = [];
  for (const c of found) if (c.f >= 1 && c.f < n && keep.every((k) => Math.abs(k.f - c.f) >= o.minGap)) keep.push(c);
  // a take short of its plan: the strongest weaker candidates, as cutChoose.ts does (off by default)
  if (o.usePlan && plan && keep.length + 1 < plan.shots) {
    const weak: { f: number; v: number }[] = [];
    for (let i = 2; i < n - 1; i++) {
      const ratio = z[i] / (bg(i, 2) + 0.02), iso = z[i] / (Math.max(z[i - 1], z[i + 1]) + 0.02);
      if (ratio >= o.ratio / 2 && iso >= 1.3) weak.push({ f: i, v: ratio * iso });
    }
    for (const d of m.dis) weak.push({ f: Math.round(d.t * m.fps), v: 100 * d.strength });
    weak.sort((a, b) => b.v - a.v);
    for (const w of weak) {
      if (keep.length + 1 >= plan.shots) break;
      if (keep.every((k) => Math.abs(k.f - w.f) >= 10)) keep.push({ f: w.f, v: w.v, kind: 'plan' });
    }
  }
  keep.sort((a, b) => a.f - b.f);
  return { frames: keep.map((k) => k.f), times: keep.map((k) => m.t[k.f] ?? k.f / m.fps), kinds: keep.map((k) => k.kind) };
}

function decode(abs: string, vf: string): Promise<Buffer | undefined> {
  return new Promise((resolve) => {
    execFile(FFMPEG, ['-v', 'error', '-i', abs, '-vf', vf, '-an', '-f', 'rawvideo', '-'], { env: childEnv(), signal: AbortSignal.timeout(120000), maxBuffer: 1 << 30, encoding: 'buffer' },
      (err, out) => resolve(err || !out.length ? undefined : out));
  });
}
function frameTimes(abs: string): Promise<{ t: number[]; fps: number } | undefined> {
  return new Promise((resolve) => {
    execFile(FFMPEG.replace(/ffmpeg$/, 'ffprobe'), ['-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=r_frame_rate:frame=pts_time', '-of', 'csv=p=0', abs],
      { env: childEnv(), signal: AbortSignal.timeout(60000), maxBuffer: 32 << 20 }, (err, out) => {
        if (err) return resolve(undefined);
        const lines = String(out).split('\n').map((x) => x.trim()).filter(Boolean);
        const rate = lines.find((l) => l.includes('/'));
        const [a, b] = (rate ?? '24/1').split('/').map(Number);
        const t = lines.filter((l) => !l.includes('/')).map((l) => Number(l.replace(/,.*$/, ''))).filter((x) => Number.isFinite(x));
        resolve(t.length ? { t, fps: a / b } : undefined);
      });
  });
}

/** Measures a take's file (two decodes and one probe, about 0.3 s for a 20 s 480p take on an M4). */
export async function measureTake(abs: string): Promise<EngineMeasures | undefined> {
  const [rgb, grey, ft] = await Promise.all([decode(abs, 'scale=64:64:flags=area,format=rgb24'), decode(abs, 'scale=32:56:flags=area,format=gray'), frameTimes(abs)]);
  if (!rgb || !ft) return undefined;
  const seconds = ft.t.length ? ft.t[ft.t.length - 1] + 1 / ft.fps : 0;
  return measuresOf(new Uint8Array(rgb.buffer, rgb.byteOffset, rgb.length), grey ? new Uint8Array(grey.buffer, grey.byteOffset, grey.length) : undefined, ft.t, ft.fps, seconds);
}

/** The same call and answer as shots.ts readTakeCuts: the seconds where a new shot starts (never 0), undefined when
 *  the file cannot be read. `seconds` is the take's length when known (cuts in its last 0.2 s are dropped, as the store
 *  does). */
export async function readTakeCutsNew(abs: string, plan: TakePlan | undefined, seconds: number | undefined, o: CutEngineOptions = DEFAULTS): Promise<number[] | undefined> {
  const m = await measureTake(abs);
  return m ? takeCutsOf(m, plan, seconds, o) : undefined;
}
/** readTakeCutsNew's answer from measures already taken (the recut tool keeps the take's fps to print frames). */
export function takeCutsOf(m: EngineMeasures, plan: TakePlan | undefined, seconds: number | undefined, o: CutEngineOptions = DEFAULTS): number[] {
  const end = seconds ?? m.seconds;
  return cutsFromMeasures(m, plan, o).times.filter((x) => x > 0 && x < end - 0.2).map((x) => Math.round(x * 1e6) / 1e6);
}
