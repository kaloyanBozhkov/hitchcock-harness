// The way to the Mac for a talk's page (/api/talks): what came back, and that nothing did. What to do about it is sending.ts's and useTalk.ts's.
import { OFFSET_HEADER, TAKE_HEADER, type BeginBody, type EndBody } from '@/lib/talk';
import type { Reply, Road } from './sending';

export const AWAY = 'Your Mac did not answer. It may be asleep, or the app is not running there.';

/** A phone waits minutes for a Mac that went to sleep, if nobody stops it. */
const WAIT_MS = 15_000;
/** The Mac looks through the whole recording at its end. */
const END_WAIT_MS = 60_000;
const BODY = { 'Content-Type': 'application/json' };

interface Answer<T> { status: number; data?: T & { error?: string } }
export async function fetchJson<T>(url: string, init: RequestInit = {}, wait = WAIT_MS): Promise<Answer<T>> {
  const stop = new AbortController();
  const late = setTimeout(() => stop.abort(), wait);
  try {
    const r = await fetch(url, { cache: 'no-store', ...init, signal: stop.signal });
    return { status: r.status, data: (await r.json().catch(() => undefined)) as Answer<T>['data'] };
  } catch { return { status: 0 }; } finally { clearTimeout(late); }
}
export const post = <T>(url: string, body: object, wait?: number): Promise<Answer<T>> => fetchJson<T>(url, { method: 'POST', headers: BODY, body: JSON.stringify(body) }, wait);

export function roadTo(base: string): Road {
  const reply = async (a: Promise<Answer<{ have?: number }>>): Promise<Reply> => { const { status, data } = await a; return { status, have: data?.have, error: data?.error }; };
  return {
    begin: (b: BeginBody) => reply(post(`${base}/begin`, b)),
    piece: (take, offset, bytes) => reply(fetchJson(`${base}/piece`, { method: 'POST', headers: { 'Content-Type': 'application/octet-stream', [TAKE_HEADER]: take, [OFFSET_HEADER]: String(offset) }, body: bytes })),
    end: async (b: EndBody) => {
      const { status, data } = await post<Reply['view'] & { have?: number }>(`${base}/end`, b, END_WAIT_MS);
      return { status, have: data?.have, error: data?.error, ...(data?.parts ? { view: data } : {}) };
    },
  };
}
