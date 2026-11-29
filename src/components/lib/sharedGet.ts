'use client';
// One GET in flight per address: callers that ask the same route at the same moment (the Edit page's cut, read by the
// page and by its parts, and twice by React's development double mount) share one request and its answer's text.
// Nothing is kept once the answer is in: the next ask reads the route afresh. Only a request sent moments ago is joined
// (JOIN_MS), so an ask made after a change was posted never takes an answer read before it.
export interface Got { ok: boolean; status: number; text: string }

const JOIN_MS = 300;
const inFlight = new Map<string, { at: number; p: Promise<Got> }>();

export function sharedGet(url: string): Promise<Got> {
  const hit = inFlight.get(url);
  if (hit && Date.now() - hit.at < JOIN_MS) return hit.p;
  const p = fetch(url, { cache: 'no-store' }).then(async (r) => ({ ok: r.ok, status: r.status, text: await r.text().catch(() => '') }));
  const entry = { at: Date.now(), p };
  inFlight.set(url, entry);
  const drop = () => { if (inFlight.get(url) === entry) inFlight.delete(url); };
  p.then(drop, drop);
  return p;
}

// Kept answers (a film's page read the same routes two and three times on each open, its parts mounting a
// moment apart: /shots x3, /cut, /left, /marks, /seen, /cut/plan x2). An answer is kept for a few seconds for the same
// film state (`stamp`, the state's time: the watcher saw no change in between); a page part that asks then takes it.
// A write to the route forgets it (forgetGet), and a read that must be fresh (the page back in view) passes no stamp
// and `fresh`.
const KEEP_STAMPED_MS = 10_000;
const KEEP_MS = 2_000;
const kept = new Map<string, { stamp?: string; at: number; p: Promise<Got> }>();

/** A GET of `url`, its answer shared with any part of the page that asked for it moments ago with the same `stamp`
 *  (within 10 s; 2 s with none); `fresh` reads it anew. A failed answer is never kept. */
export function keptGet(url: string, stamp?: string, fresh = false): Promise<Got> {
  const hit = kept.get(url);
  if (!fresh && hit && hit.stamp === stamp && Date.now() - hit.at < (stamp !== undefined ? KEEP_STAMPED_MS : KEEP_MS)) return hit.p;
  const p = fresh ? fetch(url, { cache: 'no-store' }).then(async (r) => ({ ok: r.ok, status: r.status, text: await r.text().catch(() => '') })) : sharedGet(url);
  const entry = { stamp, at: Date.now(), p };
  kept.set(url, entry);
  const drop = () => { if (kept.get(url) === entry) kept.delete(url); };
  p.then((g) => { if (!g.ok) drop(); }, drop);
  // the map holds a few dozen addresses at most; old entries go when another is kept
  if (kept.size > 64) for (const [k, v] of kept) if (Date.now() - v.at > KEEP_STAMPED_MS) kept.delete(k);
  return p;
}

/** After a write to the route: its kept answer goes (the next ask reads it anew). */
export function forgetGet(url: string): void {
  kept.delete(url);
  inFlight.delete(url);
}

/** The answer's JSON, `{}` when it is not JSON. */
export const gotJson = <T,>(g: Got): T => { try { return JSON.parse(g.text) as T; } catch { return {} as T; } };
