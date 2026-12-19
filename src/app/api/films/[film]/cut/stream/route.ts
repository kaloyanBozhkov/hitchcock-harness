// The phone's cut stream (src/server/edit/stream.ts): the cut as the page shows it, played as one HLS stream
// made of 480p pieces kept by what their frames are, with the whole cut's sound beside them. Nothing is saved as a
// version and nothing is written into the cut or cut/renders/: the pieces live in cut/stream.nosync/.
//   POST { source: 'working' | 'v<n>', rev?, go? } → 202 StreamState { sid, state: ask|building|ready|failed|stopped,
//        percent, pieces, toMake, soundToMake, guess, url? }: starts making what is missing (or finds it made); a build
//        guessed over 30 s answers state 'ask' and starts only with go: true. `rev`: the working
//        cut's rev the page shows; another rev on the server answers 409 code "stale" (read the cut again).
//        A cut with planned clips: 409. Under MOCK=boards: 404 code "mock"; with HARNESS_PHONE_STREAM=0: 404 code "off"
//        (either way the page keeps the 480p file's way).
//   GET ?sid=<sid> → StreamState, or 404 when this server neither made it nor has all its files.
import { connection } from 'next/server';
import { isMock } from '@/fixtures/mock';
import { errorResponse, NO_STORE, routeFilm } from '@/server/edit/http';
import { startStream, streamState } from '@/server/edit/stream';
import { CutError, isVersion, readVersion, validateTimeline } from '@/server/edit/timeline';
import { diskStore, peekWorking } from '@/server/edit/working';
import type { Timeline } from '@/server/types';

type Ctx = { params: Promise<{ film: string }> };

/** HARNESS_PHONE_STREAM=0 on the server: no stream is made; the phone keeps the 480p file's way (read on every ask, so
 *  a restart with it set switches the stream off without a new build). */
const switchedOff = () => process.env.HARNESS_PHONE_STREAM === '0';

export async function POST(req: Request, ctx: Ctx): Promise<Response> {
  await connection();
  try {
    if (switchedOff()) return Response.json({ error: 'the phone stream is switched off on the server (HARNESS_PHONE_STREAM=0)', code: 'off' }, { status: 404, headers: NO_STORE });
    if (isMock()) return Response.json({ error: 'no cut stream in sample-data mode', code: 'mock' }, { status: 404, headers: NO_STORE });
    const body = (await req.json().catch(() => ({}))) as { source?: unknown; rev?: unknown; go?: unknown };
    const film = await routeFilm((await ctx.params).film);
    const source = body.source ?? 'working';
    let raw: Timeline;
    let base: Timeline | undefined;
    if (source === 'working') {
      const w = (await peekWorking(diskStore(film)))?.working;
      if (!w) throw new CutError('this film has no working cut yet', 404);
      if (typeof body.rev === 'number' && body.rev !== w.rev) return Response.json({ error: 'the working cut has changed since the page read it', code: 'stale', rev: w.rev }, { status: 409, headers: NO_STORE });
      // checked as a version of it would be (render.ts checkTimeline): its files there and long enough
      raw = { version: 'v1', fps: w.fps, width: w.width, height: w.height, at: w.at, tracks: w.tracks, markers: w.markers ?? [] };
      base = isVersion(w.version) ? await readVersion(film, w.version).catch(() => undefined) : undefined;
    } else if (isVersion(source)) {
      raw = await readVersion(film, source);
      base = raw.basedOn && isVersion(raw.basedOn) ? await readVersion(film, raw.basedOn).catch(() => undefined) : undefined;
    } else throw new CutError('source must be "working" or "v<n>"');
    const { timeline, problems } = await validateTimeline(raw, film, { base });
    if (!timeline) throw new CutError(`the cut does not check out:\n  ${problems.join('\n  ')}`, 422, problems);
    return Response.json(await startStream(film, timeline, { go: body.go === true }), { status: 202, headers: NO_STORE });
  } catch (e) {
    const status = (e as { status?: number }).status;
    if (!(e instanceof CutError) && status === 409) return Response.json({ error: (e as Error).message, code: 'planned' }, { status: 409, headers: NO_STORE });
    return errorResponse(e);
  }
}

export async function GET(req: Request, ctx: Ctx): Promise<Response> {
  await connection();
  try {
    if (isMock()) return Response.json({ error: 'no cut stream in sample-data mode', code: 'mock' }, { status: 404, headers: NO_STORE });
    const film = await routeFilm((await ctx.params).film);
    const sid = new URL(req.url).searchParams.get('sid') ?? '';
    const st = await streamState(film, sid);
    if (!st) return Response.json({ error: 'no such stream here' }, { status: 404, headers: NO_STORE });
    return Response.json(st, { headers: NO_STORE });
  } catch (e) {
    return errorResponse(e);
  }
}
