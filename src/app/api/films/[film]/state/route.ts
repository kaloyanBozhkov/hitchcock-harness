import { connection } from 'next/server';
import { isMock, mockState, mockWatch } from '@/fixtures/mock';
import { getFilmState } from '@/server/films/state';
import { liveFlow } from '@/server/flow';
import { followFilm, watchFilm } from '@/server/films/watcher';
import { jsonOrUnchanged } from '@/server/answer';
import { stateSse as sse } from '@/server/films/stateStream';
import { toWire } from '@/lib/stateWire';

// GET FilmState (with `warnings` and an `extra` side channel); ?stream=1 → SSE: the state now,
// then again on every change the watcher sees in the film's folder. Each frame's `id:` is a hash of the
// state, so a reconnect (Last-Event-ID) that already has it gets nothing until the next change. Through
// a Cloudflare tunnel the stream is short (see src/server/sse.ts).
// The page says which state it holds, and the same state is not sent again (1 to 7 MB a film switch):
// the plain read answers 304 with no body to If-None-Match "<its ETag>", and the stream's first frame is
// `event: same` (with the id) instead of the whole state when the page opened it with ?have=<that id>.
// a sample film's time, moved on each change in memory, so the plain read gives what the stream announced (the stream
// sends only the new id: the page reads the state, src/server/films/stateStream.ts)
const mockStamps = ((globalThis as unknown as { __hhMockStateStamps?: Map<string, string> }).__hhMockStateStamps ??= new Map());
/** One new time per change, however many pages listen (each stream's listener is told the same change at once). */
const newMockStamp = (film: string): void => {
  const at = mockStamps.get(film);
  if (!at || Date.now() - Date.parse(at) > 100) mockStamps.set(film, new Date().toISOString());
};
// a sample film follows the live flow too (HARNESS_FLOW_DIR on a side server), read when the route is asked
let mockFlow: { version: string } | undefined;
const mockNow = (film: string): ReturnType<typeof mockState> => {
  const s = mockState(film);
  const at = mockStamps.get(film);
  const f = s && mockFlow ? { ...s, flow: mockFlow } : s;
  return f && at ? { ...f, updatedAt: at } : f;
};

export async function GET(req: Request, { params }: RouteContext<'/api/films/[film]/state'>) {
  await connection();
  const { film } = await params;
  const stream = new URL(req.url).searchParams.get('stream') === '1';
  if (isMock()) {
    mockFlow = { version: (await liveFlow()).version };
    const state = mockNow(film);
    if (!state) return Response.json({ error: `No film "${film}"` }, { status: 404 });
    // a change in memory (a sample release, stage 3; a sample story or script saved, ASKS 64) sends the state again,
    // read afresh, with a new time, as the watcher would
    return stream ? sse(req, (write) => { write(state); return mockWatch(film, () => { newMockStamp(film); write(mockNow(film) ?? state); }); }) : jsonOrUnchanged(req, toWire(state));
  }
  // a page that follows the film: its watch first, so the state read next is newer than it and stays trusted while it
  // runs (no second build and push when the watch starts; src/server/films/watcher.ts)
  if (stream) await watchFilm(film).catch(() => undefined);
  const state = await getFilmState(film);
  if (!state) return Response.json({ error: `No film "${film}" in the registry (or the studio folder is missing)` }, { status: 404 });
  // the copy for the browser, without what the state carries twice (src/lib/stateWire.ts)
  if (!stream) return jsonOrUnchanged(req, toWire(state));
  return sse(req, (write) => {
    write(state);
    let stop: (() => void) | undefined;
    let closed = false;
    // a film no watch can follow (no repo, a watch that would not open) is built again every few seconds instead: with
    // pings alone the page never polled and a change on disk never reached it (review)
    void followFilm(film, write, {}, state.updatedAt).then(async (un) => {
      if (closed) return un();
      stop = un;
      // a change between the first read and the subscription reached no one: the state as it is now, when it is another
      const now = await getFilmState(film).catch(() => undefined);
      if (!closed && now && now !== state) write(now);
    });
    return () => {
      closed = true;
      stop?.();
    };
  });
}
