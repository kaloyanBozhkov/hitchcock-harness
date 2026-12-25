// GET /api/films/<film>/castables → the Workshop's characters for a Blender film, those that can be cast first, each other
// with why it can't, and the people in the film they could be (server/workshop/cast.ts). 409 on a Higgsfield film.
import { connection } from 'next/server';
import { isMock } from '@/fixtures/mock';
import { castables, type Castables } from '@/server/workshop/cast';
import { failure } from '@/server/workshop/failure';

export async function GET(_req: Request, { params }: RouteContext<'/api/films/[film]/castables'>): Promise<Response> {
  await connection();
  const { film } = await params;
  const none: Castables = { models: [], people: [], free: 'C01', blocked: 'The sample films cast nobody.' };
  if (isMock()) return Response.json(none);
  try {
    return Response.json(await castables(film), { headers: { 'cache-control': 'no-store' } });
  } catch (e) {
    return failure(e);
  }
}
