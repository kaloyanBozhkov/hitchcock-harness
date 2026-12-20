'use client';
// The phone's cut stream, page side (server: src/server/edit/stream.ts). On a phone that plays HLS itself
// (Safari on an iPhone), the cut as the page shows it (the working cut, `rev`) is asked for as one stream: POST
// …/cut/stream, then its state followed every half second while its missing pieces are made, then the master playlist's
// URL handed to the file player. Nothing is saved as a version.
// - The same pictures and sound give the same stream (its `sid`): a change that does not touch them (a marker, a note,
//   a name) answers the stream already playing, and the player is never taken away while that answer comes.
// - A build the server guesses longer than 30 s waits for a press (state 'ask': "Prepare to play").
// - A browser that cannot play HLS by itself (desktop Chrome, Firefox), sample-data mode, a stream that failed to build,
//   the server's HARNESS_PHONE_STREAM=0, or ?stream=0 on the page: `fallback`, and the page keeps the 480p file's way
//   ("Render it in 480p"). No HLS library is loaded. ?stream=1 forces the stream (to try it).
// - A stream made but that does not PLAY (an error on the element, no start within 6 s of a press, a stall of 5 s with
//   nothing loaded: streamWatch.ts): the 480p's way for the rest of the page visit, with one quiet line; never retried
//   in a loop.
import { useCallback, useEffect, useRef, useState } from 'react';

export interface CutStreamState { sid: string; state: 'ask' | 'building' | 'ready' | 'failed' | 'stopped'; percent: number; url?: string; guess?: number; error?: string }
export interface CutStream {
  /** The master playlist to play: the stream of exactly the cut shown. */
  url?: string;
  /** In the play button's place: being made (its percent), or waiting for a press (its guessed seconds). */
  ctl?: { state: 'preparing'; percent: number } | { state: 'prepare'; guess: number; go: () => void };
  /** The stream's way is not open here (no HLS in this browser, sample data, a failure): the 480p file's way. */
  fallback: boolean; error?: string;
  /** The stream was made but did not play here (streamWatch.ts): the 480p's way for the rest of this page visit, said
   *  in one quiet line; it is never asked for again on this visit. */
  didNotPlay?: string;
  /** Tell it the stream did not play (the player's watch). */
  failPlay: (why: string) => void;
  /** ?stream=1 on the page: the stream even where the phone has a file of the cut, or the browser says no HLS. */
  forced: boolean;
}

/** The page's ?stream= flag: '0' off, '1' forced (for trying it), else undefined. */
export function streamFlag(): '0' | '1' | undefined {
  if (typeof location === 'undefined') return undefined;
  const v = new URLSearchParams(location.search).get('stream');
  return v === '0' || v === '1' ? v : undefined;
}

/** Can this browser play HLS in a <video> by itself? (Safari, on the iPhone and the Mac.) */
export function playsHls(): boolean {
  if (typeof document === 'undefined') return false;
  return document.createElement('video').canPlayType('application/vnd.apple.mpegurl') !== '';
}

export function useCutStream(film: string, on0: boolean, rev: number | undefined): CutStream {
  const [flag] = useState(streamFlag);
  const on = on0 && flag !== '0';
  const [hls0] = useState(playsHls);
  const hls = hls0 || flag === '1';
  const [didNotPlay, setDidNotPlay] = useState<string>();
  const failPlay = useCallback((why: string) => setDidNotPlay((x) => x ?? why), []);
  const [st, setSt] = useState<CutStreamState>();
  const [ready, setReady] = useState<{ sid: string; url: string }>();
  const [off, setOff] = useState<string>();
  const live = on && hls && !off && !didNotPlay && rev !== undefined;
  const asked = useRef(0);
  const ask = useCallback(async (go = false) => {
    const n = ++asked.current;
    try {
      const r = await fetch(`/api/films/${encodeURIComponent(film)}/cut/stream`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ source: 'working', rev, ...(go ? { go: true } : {}) }) });
      const j = (await r.json().catch(() => ({}))) as CutStreamState & { code?: string; error?: string };
      if (n !== asked.current) return;
      if (r.status === 409 && j.code === 'stale') return;          // the page reads the newer cut, then asks again
      if (!r.ok) { setOff(j.code === 'mock' ? 'sample data' : j.code === 'off' ? 'switched off on the server' : j.error ?? `the server answered ${r.status}`); return; }
      setSt(j);
      if (j.state === 'ready' && j.url) setReady({ sid: j.sid, url: j.url });
    } catch {
      if (n === asked.current) setOff('the harness server is not answering');
    }
  }, [film, rev]);
  // asked again when the cut changes (a short wait: a run of edits asks once)
  useEffect(() => {
    if (!live) return;
    const t = setTimeout(() => void ask(), 250);
    return () => clearTimeout(t);
  }, [live, ask]);
  // followed while it is made
  const building = live && st?.state === 'building' ? st.sid : undefined;
  useEffect(() => {
    if (!building) return;
    const t = setInterval(() => {
      void fetch(`/api/films/${encodeURIComponent(film)}/cut/stream?sid=${building}`, { cache: 'no-store' }).then((r) => (r.ok ? r.json() : undefined)).then((j?: CutStreamState) => {
        if (!j || j.sid !== building) return;
        setSt((s) => (s?.sid === j.sid ? j : s));
        if (j.state === 'ready' && j.url) setReady({ sid: j.sid, url: j.url });
      }).catch(() => {});
    }, 500);
    return () => clearInterval(t);
  }, [building, film]);

  const forced = flag === '1';
  const base = { failPlay, forced };
  if (!on) return { fallback: false, ...base };
  if (didNotPlay) return { fallback: true, error: didNotPlay, didNotPlay, ...base };
  // a failed build: the 480p's way for this cut (the next change asks for a stream again)
  const failed = st?.state === 'failed' ? st.error ?? 'the stream failed' : undefined;
  if (!hls || off || failed) return { fallback: true, error: off ?? failed, ...base };
  // the stream ready is the one asked for last, or nothing newer has been answered yet (an answer for the same pictures
  // and sound names the same sid: the player stays)
  const current = st && ready && st.sid === ready.sid ? ready.url : !st || st.sid === ready?.sid ? ready?.url : undefined;
  if (current) return { url: current, fallback: false, ...base };
  if (st?.state === 'ask') return { fallback: false, ...base, ctl: { state: 'prepare', guess: st.guess ?? 0, go: () => { setSt({ ...st, state: 'building', percent: 0 }); void ask(true); } } };
  return { fallback: false, ...base, ctl: { state: 'preparing', percent: st?.state === 'building' ? st.percent : 0 } };
}
