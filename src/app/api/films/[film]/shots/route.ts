// GET → every take of the film that has a video file, cut into its shots ({takes, waiting}), each with the model and
// size it was made with (`madeBy`, server/films/read/takeMade.ts). Takes not read
// yet are queued (one ffmpeg at a time) and come back as "waiting"; the Edit page asks again until none wait.
import { connection } from 'next/server';
import { isMock } from '@/fixtures/mock';
import { landSample, mockShots } from '@/fixtures/shots';
import { day1Shots } from '@/fixtures/day1';
import { errorResponse, NO_STORE, routeFilm } from '@/server/edit/http';
import { filmShots } from '@/server/edit/shots';
import { withMadeBy } from '@/server/films/read/takeMade';
import { kickPlacing, placeViews } from '@/server/edit/placeRun';
import { viewOf } from '@/server/edit/placeRecord';

type Ctx = { params: Promise<{ film: string }> };

export async function GET(_req: Request, ctx: Ctx): Promise<Response> {
  await connection();
  // sample-data mode: the sample film's takes, derived from its hand-written cut (src/fixtures/shots.ts)
  if (isMock()) { const f = (await ctx.params).film; return Response.json(day1Shots(f, () => mockShots('the-lighthouse')) ?? mockShots(f), { headers: NO_STORE }); }
  try {
    const film = await routeFilm((await ctx.params).film);
    // each take with the model and size it was made with: the Edit page names them, no request of its own
    const r = await filmShots(film);
    const takes = await withMadeBy(film, r.takes);
    // the placing engine's records, unless the engine is off for the film: each take's `place`; off, nothing is
    // added and the answer is as before. A take that landed while nothing filed it is filed in the background.
    const views = await placeViews(film, takes).catch(() => undefined);
    if (!views) return Response.json({ ...r, takes }, { headers: NO_STORE });
    void kickPlacing(film).catch(() => undefined);
    return Response.json({ ...r, takes: takes.map((t) => { const v = views.get(t.src); return v ? { ...t, place: viewOf(v) } : t; }) }, { headers: NO_STORE });
  } catch (e) {
    return errorResponse(e);
  }
}

/** Sample mode only (the browser tests): `{land: true}` lands the sample variation being made, `{land: false}` puts it
 *  back to being made. In this server's memory; nothing is written. Refused on a real film. */
export async function POST(req: Request, ctx: Ctx): Promise<Response> {
  await connection();
  if (!isMock()) return Response.json({ error: 'sample mode only' }, { status: 403, headers: NO_STORE });
  const body = (await req.json().catch(() => ({}))) as { land?: unknown };
  const film = (await ctx.params).film;
  landSample(film, body.land === true);
  return Response.json(mockShots(film), { headers: NO_STORE });
}
