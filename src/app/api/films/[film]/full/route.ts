// GET → FullInfo: the full-size pictures on disk for the Edit page's 1080p view (src/server/edit/fullsize.ts). Read-only.
// POST (sample-data mode only, the browser test's hook): {land: "<a take's …-480p.mp4>"} makes that take's
// full-size file "land" in memory and sends the film's state again; {clear: true} forgets them. 404 on a real server.
import { connection } from 'next/server';
import { isMock, mockPoke } from '@/fixtures/mock';
import { sampleFull, sampleLand } from '@/fixtures/masters';
import { errorResponse, NO_STORE, routeFilm } from '@/server/edit/http';
import { readFullSize } from '@/server/edit/fullsize';

type Ctx = { params: Promise<{ film: string }> };

export async function GET(_req: Request, ctx: Ctx): Promise<Response> {
  await connection();
  const slug = (await ctx.params).film;
  if (isMock()) return Response.json(sampleFull(slug), { headers: NO_STORE });
  try {
    return Response.json(await readFullSize(await routeFilm(slug)), { headers: NO_STORE });
  } catch (e) {
    return errorResponse(e);
  }
}

export async function POST(req: Request, ctx: Ctx): Promise<Response> {
  await connection();
  if (!isMock()) return Response.json({ error: 'not found' }, { status: 404 });
  const slug = (await ctx.params).film;
  const body = (await req.json().catch(() => ({}))) as { land?: unknown; clear?: unknown };
  const hi = body.clear === true ? undefined : sampleLand(slug, typeof body.land === 'string' ? body.land : undefined);
  if (body.clear !== true && !hi) return Response.json({ error: 'land: a take\'s "…-480p.mp4" src' }, { status: 400 });
  if (body.clear === true) sampleLand(slug, undefined);
  mockPoke(slug);
  return Response.json({ ok: true, ...(hi ? { file: hi } : {}) }, { headers: NO_STORE });
}
