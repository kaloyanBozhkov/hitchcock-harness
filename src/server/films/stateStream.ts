// The film state's event stream (GET /api/films/<film>/state?stream=1). It never carries the state itself (a
// change pushed the whole raw state, 1.36 MB for another film, to every open page, on every step of the Edit page):
// - `event: changed` with the new state's id: the page reads the state (GET …/state with If-None-Match: compressed, or
//   304 when it has it already); the read gives the newest state, never an older one than the event named
// - `event: stamp` when only the state's time changed (a change told whose content is the same, as a step of the Edit
//   page: the cut lives in its own files): `{"from":<id the page holds>,"updatedAt":<new time>}`; the page puts the new
//   time in its copy (the wire JSON starts with updatedAt, stateWire.ts) and has the new id, so it reads its side files
//   again (the cut, the shots) without reading the state. A page holding another state reads it, as for `changed`
// - `event: same` on a first open with ?have=<id> of the state now; on a reconnect (Last-Event-ID) holding it, nothing
// - a ping event every 15 s
import { jsonWithId, stampPrefix } from '../answer';
import { toWire } from '@/lib/stateWire';
import type { FilmState } from '../types';
import { shortStream, TUNNEL_RETRY_MS, viaTunnel } from '../sse';

/** True when two wire JSONs of a state differ only in their time (both start with it, stateWire.ts). */
export function sameButTime(a: string, b: string): boolean {
  const pa = stampPrefix(a), pb = stampPrefix(b);
  return pa > 0 && pb > 0 && a.length - pa === b.length - pb && a.slice(pa) === b.slice(pb);
}

/** A text/event-stream response: per new state a small `changed` or `stamp` event (never the state), nothing for the
 *  state the client has, a ping event every 15 s. The first state, when it is the one the page said it holds (?have=),
 *  is an `event: same` frame with its id only. */
export function stateSse(req: Request, start: (write: (s: object) => void) => (() => void) | void): Response {
  const signal = req.signal;
  const enc = new TextEncoder();
  const short = viaTunnel(req);
  const reconnect = req.headers.get('last-event-id') ?? undefined;
  const have = new URL(req.url).searchParams.get('have') ?? undefined;
  let last = reconnect ?? have;
  // the JSON of the state named `last`, when this stream knows it (to tell a change of time only from a change)
  let lastJson: string | undefined;
  let first = true;
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      let open = true;
      const send = (chunk: string): void => {
        if (!open) return;
        try {
          controller.enqueue(enc.encode(chunk));
        } catch {
          open = false; // the client went away
        }
      };
      let stop: (() => void) | void = undefined;
      let done = false;
      // a named event the page hears (a comment fires nothing in EventSource): without it a quiet film looked like a
      // dead stream and the page fetched the whole state again every 15 s (1.2 MB for a long film) and re-rendered
      const ping = setInterval(() => send('event: ping\ndata: \n\n'), 15_000);
      const close = (): void => {
        if (done) return;
        done = true;
        open = false;
        clearInterval(ping);
        ender.stop();
        stop?.();
        try {
          controller.close();
        } catch {
          // already closed
        }
      };
      const ender = shortStream(short, close);
      if (short) send(`retry: ${TUNNEL_RETRY_MS}\n\n`);
      stop = start((s) => {
        // the copy for the browser, without what the state carries twice (src/lib/stateWire.ts)
        const w = toWire(s as FilmState);
        const { json, id } = jsonWithId(w);
        const opening = first;
        first = false;
        if (id === last) {
          lastJson = json;
          // the page opened the stream holding this very state: it hears it is current (and the id, for a reconnect)
          if (opening && !reconnect) send(`id: ${id}\nevent: same\ndata: ${id}\n\n`);
          return;
        }
        const from = last;
        const same = lastJson !== undefined && sameButTime(lastJson, json);
        last = id;
        lastJson = json;
        if (same && from) send(`id: ${id}\nevent: stamp\ndata: ${JSON.stringify({ from, updatedAt: w.updatedAt })}\n\n`);
        else send(`id: ${id}\nevent: changed\ndata: ${id}\n\n`);
        ender.news();
      });
      signal.addEventListener('abort', close);
    },
  });
  return new Response(body, { headers: { 'content-type': 'text/event-stream', 'cache-control': 'no-cache, no-transform', connection: 'keep-alive' } });
}
