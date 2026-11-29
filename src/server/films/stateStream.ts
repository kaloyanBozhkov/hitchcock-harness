// The film state's event stream (GET /api/films/<film>/state?stream=1): one `data:` frame per state, with a hash of it as
// the frame's id, and a ping event every 15 s. A state the client already holds is not sent: on a reconnect
// (Last-Event-ID) nothing until the next change; on a first open with ?have=<id> an `event: same` frame with that id.
// What is sent is the state's wire copy (src/lib/stateWire.ts), as for the plain read.
import { jsonWithId } from '../answer';
import { toWire } from '@/lib/stateWire';
import type { FilmState } from '../types';
import { shortStream, TUNNEL_RETRY_MS, viaTunnel } from '../sse';

/** A text/event-stream response: one `data:` frame per state (skipped when the client has it), a ping event every 15 s.
 *  The first state, when it is the one the page said it holds (?have=), is an `event: same` frame with its id only. */
export function stateSse(req: Request, start: (write: (s: object) => void) => (() => void) | void): Response {
  const signal = req.signal;
  const enc = new TextEncoder();
  const short = viaTunnel(req);
  const reconnect = req.headers.get('last-event-id') ?? undefined;
  const have = new URL(req.url).searchParams.get('have') ?? undefined;
  let last = reconnect ?? have;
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
        const { json, id } = jsonWithId(toWire(s as FilmState));
        const opening = first;
        first = false;
        if (id === last) {
          // the page opened the stream holding this very state: it hears it is current (and the id, for a reconnect)
          if (opening && !reconnect) send(`id: ${id}\nevent: same\ndata: ${id}\n\n`);
          return;
        }
        last = id;
        send(`id: ${id}\ndata: ${json}\n\n`);
        ender.news();
      });
      signal.addEventListener('abort', close);
    },
  });
  return new Response(body, { headers: { 'content-type': 'text/event-stream', 'cache-control': 'no-cache, no-transform', connection: 'keep-alive' } });
}
