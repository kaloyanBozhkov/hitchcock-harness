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
// "Updating" mark, and what sends a choice or an answer waits for the fresh state).
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import type { FilmState } from '@/server/types';
import { listedKeys, withSent } from '@/components/lib/sent';
import { unsend, useSent } from './choices';
import { keptState, keepState } from './keptStates';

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
    // the state as last read, word for word: the same state again (a poll, a reconnect, the kept copy read again) is
    // not a new state, so the whole app does not render again and the pages do not fetch their own data again
    let lastRaw = keptState(film)?.raw ?? '';
    let fresh = false;
    const take = (raw: string): void => {
      if (!live) return;
      if (raw === lastRaw) { if (!fresh) { fresh = true; setV((p) => ({ ...p, fresh: true })); } return; }
      try {
        const state = JSON.parse(raw) as FilmState;
        lastRaw = raw;
        fresh = true;
        keepState(film, state, raw);
        setV({ state, fresh: true });
      } catch { /* a partial frame */ }
    };
    const load = (initial: boolean) =>
      fetch(`/api/films/${film}/state`, { cache: 'no-store' })
        .then(async (r) => {
          if (r.ok) { take(await r.text()); return; }
          const error = ((await r.json().catch(() => ({}))) as { error?: string }).error ?? `state: ${r.status}`;
          // a kept copy stays on screen (still marked as not fresh) when the read fails
          if (live && initial) setV((p) => ({ ...p, error: p.state ? undefined : error }));
        })
.catch(() => { if (live && initial) setV((p) => ({...p, error: p.state ? undefined: 'The harness server is not answering' })); });
    void load(true);
    reload.current = () => { void load(false); };
    const es = new EventSource(`/api/films/${film}/state?stream=1`);
    es.onopen = () => { lastHeard = Date.now(); };
    es.addEventListener('ping', () => { lastHeard = Date.now(); });
    es.onmessage = (m) => {
      lastHeard = Date.now();
      take(m.data);
    };
    const timer = setInterval(() => {
      const now = Date.now();
      if (now - lastHeard > SILENT_AFTER_MS && now - lastPoll >= POLL_MS) {
        lastPoll = now;
        void load(false);
      }
    }, 1000);
    return () => { live = false; es.close(); clearInterval(timer); };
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
