// Where the cuts of a take are, checked against its plan (for one, a take whose
// first cut, a soft one at 2.24 s, was missed). Pure: from what ffmpeg measured of each frame, nothing read or written here.
//
// The hard cuts are found as before: every frame whose scene score is over THRESHOLD (0.25, found every cut and no
// false one in the fourteen takes tried on 13 Nov). A take whose plan wants more shots than that gives is looked at
// again, and only then (measured on the 191 takes of four films):
//  - a quick soft cut: a frame scored from LOW (0.12) up, its change spread over the frames around it (film A S1 take 2
//    at 2.24-2.32 s scores 0.154; film B S4 take 1, a blur at 19.32-19.36 s, scores 0.137). Between 0.12 and
//    0.25 there are also frames that are no cut (a jump at a whole second in FIX-step-S11, 0.147), so these only fill
//    a planned cut that is missing;
//  - a dissolve or fade over a few frames to a second: a frame in the middle of a stretch that is the mix of its two
//    ends, whose ends differ in what they show and not only in how bright they are (film B S2 takes 1 and 2,
//    dissolves of about 0.8 s that score under 0.01 per frame, read 11 and 23 here; no stretch outside a cut reads
//    over 5.9 in the 191 takes, a light coming up in one shot is left out by the brightness test). Also only to fill.
// A cut put inside a soft change stands on its middle frame. The candidates nearest where the plan expects its missing
// cuts are taken first, the strongest otherwise, until the count fits or none is left. More shots than planned keep
// every cut found (the model sometimes adds one): the take is marked, nothing is taken away.

export const THRESHOLD = 0.25;
/** The lowest scene score a quick soft cut may have (only to fill a missing planned cut). */
export const LOW = 0.12;
/** The least a dissolve reads: how far apart its two ends are over how far its middle is from their mix. */
export const DISSOLVE = 8;
/** The least the two ends of a dissolve differ once each is brought to the same brightness and contrast. */
export const STRUCTURE = 0.35;
/** No cut is added nearer than this to another cut or to either end of the take (s). */
export const GAP = 0.4;
/** The half-lengths of the stretches looked at for a dissolve, in seconds (3, 5, 8 and 12 frames at 25 fps). */
const HALVES = [0.12, 0.2, 0.32, 0.48];
/** The version of the reading: a take stored before it is read again once when its count is off its plan. */
export const CUT_METHOD = 2;

/** What ffmpeg measured of each frame: its time and its scene score (0 to 1). */
export interface FrameScores { t: number[]; s: number[] }
/** Each frame shrunk to `w` × `h` grey pixels, one after another. */
export interface Tiny { w: number; h: number; data: Uint8Array }
/** What the take was planned to be: its number of shots and, when known, where its cuts were planned (s), and the
 *  planned length those times are of. `from` says where it was read, in words. */
export interface TakePlan { shots: number; cuts?: number[]; seconds?: number; from: string }
export interface Added { t: number; kind: 'soft' | 'dissolve'; strength: number }

const round6 = (x: number) => Math.round(x * 1e6) / 1e6;

/** The hard cuts: frames over THRESHOLD, past the first 0.2 s and, when the length is known, before its last 0.2 s. */
export function hardCuts(sc: FrameScores, seconds?: number): number[] {
  const out: number[] = [];
  sc.t.forEach((t, i) => { if (sc.s[i] > THRESHOLD && t > 0.2 && (seconds === undefined || t < seconds - 0.2)) out.push(round6(t)); });
  return out;
}

/** "lavfi.scene_score" per frame from ffmpeg's `metadata=print` lines. */
export function parseScores(text: string): FrameScores {
  const t: number[] = [], s: number[] = [];
  for (const line of text.split('\n')) {
    const f = /pts_time:([0-9.]+)/.exec(line);
    if (f) { t.push(Number(f[1])); s.push(0); continue; }
    const m = /^lavfi\.scene_score=([0-9.]+)/.exec(line);
    if (m && s.length) s[s.length - 1] = Number(m[1]);
  }
  return { t, s };
}

const frameCount = (tiny: Tiny) => Math.floor(tiny.data.length / (tiny.w * tiny.h));

/** The mean difference of each frame from the one before (0 for the first). */
export function frameDiffs(tiny: Tiny): number[] {
  const px = tiny.w * tiny.h, n = frameCount(tiny), d = tiny.data;
  const out = new Array<number>(n).fill(0);
  for (let i = 1; i < n; i++) {
    let sum = 0;
    for (let k = 0; k < px; k++) sum += Math.abs(d[i * px + k] - d[(i - 1) * px + k]);
    out[i] = sum / px;
  }
  return out;
}

function median(xs: number[]): number {
  if (!xs.length) return 0;
  const a = [...xs].sort((x, y) => x - y);
  return a.length % 2 ? a[(a.length - 1) / 2] : (a[a.length / 2 - 1] + a[a.length / 2]) / 2;
}

/** The quick soft cuts: frames scored from LOW up to THRESHOLD; each stands on the middle frame of the frames around
 *  it that change well over the shot's own movement (at most six), the frame itself when there are no frames. */
export function softCuts(sc: FrameScores, diffs?: number[]): Added[] {
  const out: Added[] = [];
  const n = sc.t.length;
  // the shot's own movement about a frame: the middle difference of the frames around it, its nearest four left out
  const bg = (i: number, d: number[]) => {
    const w: number[] = [];
    for (let j = Math.max(1, i - 15); j < Math.min(n, i + 16); j++) if (Math.abs(j - i) > 4) w.push(d[j]);
    return median(w);
  };
  for (let i = 1; i < n; i++) {
    if (sc.s[i] < LOW || sc.s[i] > THRESHOLD) continue;
    let a = i, b = i;
    if (diffs && diffs.length === n) {
      const base = bg(i, diffs);
      const high = (j: number) => diffs[j] > Math.max(2.5 * base, base + 1.5);
      while (a - 1 >= 1 && i - (a - 1) < 6 && high(a - 1)) a--;
      while (b + 1 < n && (b + 1) - a < 6 && high(b + 1)) b++;
    }
    const mid = a + Math.floor((b - a + 1) / 2);
    out.push({ t: round6(sc.t[b === a ? i : mid]), kind: 'soft', strength: sc.s[i] / THRESHOLD });
  }
  return out;
}

/** The dissolves and fades: stretches whose middle frames are the mix of their two ends (DISSOLVE) and whose ends show
 *  different things (STRUCTURE). Overlapping stretches are one; each stands on the middle frame of all of them. */
export function dissolves(tiny: Tiny, t: number[]): Added[] {
  const px = tiny.w * tiny.h, n = Math.min(frameCount(tiny), t.length), d = tiny.data;
  if (n < 8) return [];
  const fps = (n - 1) / Math.max(1e-6, t[n - 1] - t[0]);
  // each frame brought to the same brightness and contrast (a light coming up is not a change of shot)
  const mean = new Float64Array(n), sd = new Float64Array(n);
  for (let i = 0; i < n; i++) {
    let s = 0, s2 = 0;
    for (let k = 0; k < px; k++) { const v = d[i * px + k]; s += v; s2 += v * v; }
    mean[i] = s / px; sd[i] = Math.sqrt(Math.max(0, s2 / px - mean[i] * mean[i])) + 4;
  }
  const hits: { lo: number; hi: number; r: number }[] = [];
  for (const half of HALVES) {
    const h = Math.max(2, Math.round(half * fps));
    const q = Math.floor(h / 2);
    for (let c = 2 * h; c < n - 2 * h; c++) {
      const A = (c - h) * px, B = (c + h) * px, M = c * px, Q1 = (c - q) * px, Q3 = (c + q) * px;
      let struct = 0, ab = 0, lin = 0;
      for (let k = 0; k < px; k++) {
        const a = d[A + k], b = d[B + k];
        struct += Math.abs((a - mean[c - h]) / sd[c - h] - (b - mean[c + h]) / sd[c + h]);
        ab += Math.abs(a - b);
        lin += Math.abs(d[M + k] - (a + b) / 2) + Math.abs(d[Q1 + k] - (0.75 * a + 0.25 * b)) + Math.abs(d[Q3 + k] - (0.25 * a + 0.75 * b));
      }
      struct /= px; ab /= px; lin /= 3 * px;
      if (struct < STRUCTURE) continue;
      const r = ab / (lin + 1);
      if (r >= DISSOLVE) hits.push({ lo: c - h, hi: c + h, r });
    }
  }
  hits.sort((x, y) => x.lo - y.lo);
  const out: Added[] = [];
  let cur: { lo: number; hi: number; r: number } | undefined;
  const close = () => { if (cur) out.push({ t: round6(t[Math.floor((cur.lo + cur.hi) / 2)]), kind: 'dissolve', strength: cur.r / DISSOLVE }); };
  for (const x of hits) {
    if (cur && x.lo <= cur.hi) { cur.hi = Math.max(cur.hi, x.hi); cur.r = Math.max(cur.r, x.r); continue; }
    close();
    cur = { ...x };
  }
  close();
  return out;
}

/** Where the plan expects the cuts the take is missing: its planned cuts (stretched to the take's length when the plan
 *  says its own) that no cut found answers, each matched to the nearest found cut in order. */
export function missingAt(found: number[], plan: TakePlan, seconds?: number): number[] {
  const p = plan.cuts?.filter((x) => Number.isFinite(x) && x > 0) ?? [];
  if (!p.length) return [];
  const k = plan.seconds && seconds ? seconds / plan.seconds : 1;
  const planned = p.map((x) => x * k);
  // greedy, in time order: a found cut answers the nearest planned cut within 1.5 s that is not answered yet
  const taken = new Set<number>();
  for (const f of found) {
    let best = -1, bd = 1.5;
    planned.forEach((x, i) => { const dd = Math.abs(x - f); if (!taken.has(i) && dd <= bd) { best = i; bd = dd; } });
    if (best >= 0) taken.add(best);
  }
  return planned.filter((_, i) => !taken.has(i));
}

export interface Chosen { cuts: number[]; added: Added[] }

/** What the small frames say, for the soft cuts: each frame's difference from the one before, and the dissolves. */
export interface Soft { diffs: number[]; dissolves: Added[] }
export const softOf = (tiny: Tiny, t: number[]): Soft => ({ diffs: frameDiffs(tiny), dissolves: dissolves(tiny, t) });

/** Does the take need its soft cuts looked for: a plan that wants more shots than the hard cuts give. */
export const isShort = (sc: FrameScores, plan: TakePlan | undefined, seconds?: number): boolean => !!plan && hardCuts(sc, seconds).length + 1 < plan.shots;

/** The take's cuts: the hard ones; when the plan wants more shots, the best quick soft cuts and dissolves are added
 *  until it fits. No plan, or as many or more shots than planned: the hard cuts alone, as before. */
export function chooseCuts(o: { scores: FrameScores; soft?: Soft; plan?: TakePlan; seconds?: number }): Chosen {
  const hard = hardCuts(o.scores, o.seconds);
  if (!o.plan || hard.length + 1 >= o.plan.shots) return { cuts: hard, added: [] };
  const end = o.seconds ?? o.scores.t[o.scores.t.length - 1] ?? 0;
  const diffs = o.soft?.diffs.length === o.scores.t.length ? o.soft.diffs : undefined;
  const cands = [...softCuts(o.scores, diffs), ...(o.soft?.dissolves ?? [])].filter((c) => c.t >= GAP && c.t <= end - GAP);
  const want = missingAt(hard, o.plan, o.seconds);
  // nearer a missing planned cut counts for more, never for less than half
  const near = (t: number) => want.length ? 0.5 + 0.5 * Math.exp(-((Math.min(...want.map((w) => Math.abs(w - t))) / 1.5) ** 2)) : 1;
  const cuts = [...hard];
  const added: Added[] = [];
  const free = (t: number) => cuts.every((c) => Math.abs(c - t) >= GAP);
  const ranked = cands.map((c) => ({ c, v: Math.min(c.strength, 3) * near(c.t) })).sort((x, y) => y.v - x.v);
  for (const { c } of ranked) {
    if (cuts.length + 1 >= o.plan.shots) break;
    if (!free(c.t)) continue;
    cuts.push(c.t);
    added.push(c);
  }
  cuts.sort((x, y) => x - y);
  return { cuts, added: added.sort((x, y) => x.t - y.t) };
}
