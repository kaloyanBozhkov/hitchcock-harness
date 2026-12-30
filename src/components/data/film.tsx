'use client';
// One film's FilmState: fetched once, then replaced on every SSE frame from the state stream.
// The stream can go quiet without an error (a tunnel that buffers it), so while it has delivered
// nothing for 20 s the state is fetched again every 15 s.
// What "Done picking" sent and the state does not show answered yet (choices.ts, Sent; the rule in lib/sent.ts, which the
// server's count of "Waiting for you" uses too) is laid over the state every
// page reads: its cards leave feed.asks and its picks are named in `sentKeys`, so "Waiting for you", its counts and
// the board drop them at once. `raw` is the state as the server sent it; `refresh` reads it again now.
// The last few films' states are kept in this browser's memory (keptStates.ts): a film opened again shows the kept
// state at once and reads it afresh behind it; until the fresh one lands `stale` is true (the frame shows a quiet
// "Updating" mark, and what sends a choice or an answer waits for the fresh state). The page tells the server which
// state it holds (the kept copy's id, or the last read's), so an unchanged state is not sent again: a 304 for the read,
// a "same" frame for the stream. The stream never carries the state (src/server/films/stateStream.ts): it says a new state
// is there (`changed`: the page reads it, compressed, or 304) or that only its time moved (`stamp`: the page puts the new
// time in its copy, and the pages read their side files again on it).
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import type { FilmState } from '@/server/types';
import { listedKeys, withSent } from '@/components/lib/sent';
import { unsend, useSent } from './choices';
import { keptState, keepState } from './keptStates';
import { whileShown } from './whileShown';
import { fromWire, withStamp } from '@/lib/stateWire';

interface FilmValue {
  state?: FilmState; raw?: FilmState; error?: string; refresh?: () => void;
  /** The state shown is the copy kept from an earlier visit; the fresh read has not come back yet. */
  stale?: boolean;
}
const Ctx = createContext<FilmValue>({});

const SILENT_AFTER_MS = 20_000;
const POLL_MS = 15_000;

export function FilmProvider({ film, children }: { film: string; children: React.ReactNode }) {
  // the kept copy of this film, shown at once while it is read afresh
  const [v, setV] = useState<{ state?: FilmState; error?: string; fresh: boolean }>(() => {
    const kept = keptState(film);
    return kept ? { state: kept.state, fresh: false } : { fresh: false };
  });
  const reload = useRef<() => void>(() => undefined);
  useEffect(() => {
    let live = true;
    let lastHeard = Date.now();
    let lastPoll = Date.now();
    // the reads in flight end with the film (React's dev double effect read every state twice, 1 to 7 MB each)
    const ac = new AbortController();
    // the state as last read, word for word: the same state again (a poll, a reconnect, the kept copy read again) is
    // not a new state, so the whole app does not render again and the pages do not fetch their own data again
    const kept = keptState(film);
    let lastRaw = kept?.raw ?? '';
    // the server's id of that state: a read says it has it (If-None-Match) and gets a 304 with no body when unchanged
    let lastId = kept?.id ?? '';
    // that state as parsed (a `stamp` event gives it a new time)
    let held: FilmState | undefined = kept?.state;
    let fresh = false;
    const markFresh = (): void => { if (live && !fresh) { fresh = true; setV((p) => ({ ...p, fresh: true })); } };
    const take = (raw: string, id: string | undefined): void => {
      if (!live) return;
      if (raw === lastRaw) { if (id) lastId = id; markFresh(); return; }
      try {
        // what the server left out because it was there twice, linked again (src/lib/stateWire.ts)
        const state = fromWire(JSON.parse(raw) as FilmState);
        lastRaw = raw;
        lastId = id ?? '';
        held = state;
        fresh = true;
        keepState(film, state, raw, lastId || undefined);
        setV({ state, fresh: true });
      } catch { /* a partial frame */ }
    };
    // reads answer in the order sent: an answer to an older read that comes after a newer one's is dropped
    let sentN = 0;
    let tookN = 0;
    // a read the stream asked for (`changed`) that failed is tried again, so the page is never left on an older state
    let retry: ReturnType<typeof setTimeout> | undefined;
    const load = (initial: boolean): Promise<void> => {
      const n = ++sentN;
      clearTimeout(retry);
      const again = (): void => { if (live && !initial) { clearTimeout(retry); retry = setTimeout(() => { void load(false); }, 2000); } };
      return fetch(`/api/films/${film}/state`, { cache: 'no-store', signal: ac.signal, headers: lastId && lastRaw ? { 'if-none-match': `"${lastId}"` } : {} })
        .then(async (r) => {
          if (r.status === 304) { if (n > tookN) tookN = n; markFresh(); return; }
          if (r.ok) {
            const raw = await r.text();
            if (n < tookN) return;
            tookN = n;
            take(raw, r.headers.get('etag')?.replace(/^W\//, '').replace(/"/g, '') || undefined);
            return;
          }
          const error = ((await r.json().catch(() => ({}))) as { error?: string }).error ?? `state: ${r.status}`;
          // a kept copy stays on screen (still marked as not fresh) when the read fails
          if (live && initial) setV((p) => ({ ...p, error: p.state ? undefined : error }));
          again();
        })
        .catch(() => {
          if (live && initial) setV((p) => ({ ...p, error: p.state ? undefined : 'The harness server is not answering' }));
          again();
        });
    };
    /** Only the time moved: the new time in the copy held, when the copy is the one the server named. */
    const stamp = (data: string, id: string | undefined): void => {
      let d: { from?: string; updatedAt?: string };
      try { d = JSON.parse(data) as typeof d; } catch { d = {}; }
      const raw = d.from && d.from === lastId && d.updatedAt && id ? withStamp(lastRaw, d.updatedAt) : undefined;
      if (!live) return;
      if (!raw || !held) { void load(false); return; }
      sentN++; tookN = sentN;   // a read in flight from before is older than this
      const state = { ...held, updatedAt: d.updatedAt! };
      held = state;
      lastRaw = raw;
      lastId = id!;
      fresh = true;
      keepState(film, state, raw, lastId);
      setV({ state, fresh: true });
    };
    reload.current = () => { void load(false); };
    // The stream opens once the first read is back, saying which state the page holds: its first frame is then only
    // "same" when nothing changed in between (it carried the whole state again before). A change in between
    // comes as `changed`, and the page reads it, so the page is never left on an older state.
    let es: EventSource | undefined;
    const openStream = (): void => {
      if (!live || es) return;
      es = new EventSource(`/api/films/${film}/state?stream=1${lastId && lastRaw ? `&have=${encodeURIComponent(lastId)}` : ''}`);
      es.onopen = () => { lastHeard = Date.now(); };
      es.addEventListener('ping', () => { lastHeard = Date.now(); });
      es.addEventListener('same', () => { lastHeard = Date.now(); markFresh(); });
      // a new state: read it (compressed, or a 304 when the page has it already)
      es.addEventListener('changed', (m) => { lastHeard = Date.now(); if ((m as MessageEvent).data !== lastId) void load(false); });
      es.addEventListener('stamp', (m) => { lastHeard = Date.now(); const e = m as MessageEvent; stamp(e.data, e.lastEventId || undefined); });
      // a whole state in the frame (a server from before the change)
      es.onmessage = (m) => {
        lastHeard = Date.now();
        take(m.data, m.lastEventId || undefined);
      };
    };
    // the page brought back by the Back button opens its stream again with the state it holds, and hears if that changed
    const stop = whileShown((back) => { lastHeard = Date.now(); if (back) openStream(); else void load(true).finally(openStream); }, () => { es?.close(); es = undefined; });
    const timer = setInterval(() => {
      const now = Date.now();
      if (now - lastHeard > SILENT_AFTER_MS && now - lastPoll >= POLL_MS) {
        lastPoll = now;
        void load(false);
      }
    }, 1000);
    return () => { live = false; ac.abort(); stop(); clearInterval(timer); clearTimeout(retry); };
  }, [film]);
  const sent = useSent(film);
  const raw = v.state;
  const stale = !!raw && !v.fresh;
  // a sent item the server's state no longer lists is answered there: it is no longer kept aside (judged on the fresh
  // state only: a kept copy older than the send would not list it either)
  useEffect(() => {
    if (!raw || stale || !sent.length) return;
    const still = listedKeys(raw);
    const done = sent.filter((x) => !still.has(x.key)).map((x) => x.key);
    if (done.length) unsend(film, done);
  }, [film, raw, stale, sent]);
  const refresh = useCallback(() => reload.current(), []);
  const value = useMemo<FilmValue>(() => ({ state: raw ? withSent(raw, sent) : raw, raw, error: v.error, refresh, stale }), [v.error, raw, sent, refresh, stale]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export const useFilm = () => useContext(Ctx);
