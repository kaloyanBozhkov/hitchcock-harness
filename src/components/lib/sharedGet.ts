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

/** The answer's JSON, `{}` when it is not JSON. */
export const gotJson = <T,>(g: Got): T => { try { return JSON.parse(g.text) as T; } catch { return {} as T; } };
