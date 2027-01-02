// PUT /api/universes/<id> {name?, style?: a style or null, in?, out?}, or {voice: {of, voice, how?}} → {universe}: only what is to change, so that two devices don't undo each
// other (workshop/actions.ts changeUniverse). The owner's own click, and the same answers as ../route.ts; 404 for no such universe.
import { connection } from 'next/server';
import { isMock } from '@/fixtures/mock';
import { changeUniverse } from '@/server/workshop/actions';
import { notAClick } from '@/server/workshop/click';
import { failure } from '@/server/workshop/failure';

export async function PUT(req: Request, { params }: RouteContext<'/api/universes/[id]'>): Promise<Response> {
  await connection();
  const no = notAClick(req.headers);
  if (no) return Response.json({ error: no }, { status: 403 });
  if (isMock()) return Response.json({ error: 'the sample server changes no universes' }, { status: 409 });
  const body = (await req.json().catch(() => undefined)) as Record<string, unknown> | undefined;
  if (!body || typeof body !== 'object') return Response.json({ error: 'body must be JSON' }, { status: 400 });
  try {
    return Response.json(await changeUniverse((await params).id, body), { headers: { 'cache-control': 'no-store' } });
  } catch (e) {
    return failure(e);
  }
}
