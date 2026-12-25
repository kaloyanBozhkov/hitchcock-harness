// POST /api/workshop/<id>/cast {film, cid, added?, name?, v, files, over?, madeIn?, heightWas?} → {done} or {ask} (server/workshop/cast.ts):
// the character is cast into a Blender film as `cid`. `added`: they are someone
// new, refused when that id is somebody's by now. `v` and `files`: the approved version as the page showed it; `over`:
// the version of the model that person has now, which it takes the place of; `madeIn`: the version of the film's style it was made in, when the page said its models differ; `heightWas`: the height the film's plan has,
// once the owner said yes to changing it.
// The owner's own click, as every button of the Workshop: 403 unless the request carries what a browser puts on a page's
// own fetch (workshop/click.ts), and it lives under /api/workshop so that Alma's hook refuses it by that name too.
import { connection } from 'next/server';
import { isMock } from '@/fixtures/mock';
import { CastFailed, castInto } from '@/server/workshop/cast';
import { notAClick } from '@/server/workshop/click';
import { failure } from '@/server/workshop/failure';

export async function POST(req: Request, { params }: RouteContext<'/api/workshop/[id]/cast'>): Promise<Response> {
  await connection();
  const { id } = await params;
  if (notAClick(req.headers)) return Response.json({ error: 'This is the owner’s own button: it works only from the film’s Characters page, in a browser' }, { status: 403 });
  if (isMock()) return Response.json({ error: 'the sample server casts nobody' }, { status: 409 });
  const b = ((await req.json().catch(() => ({}))) ?? {}) as Record<string, unknown>;
  const text = (v: unknown) => (typeof v === 'string' ? v : '');
  try {
    const got = await castInto(id, { film: text(b.film), cid: text(b.cid), added: b.added === true, name: text(b.name), v: b.v, files: b.files, over: b.over, madeIn: b.madeIn, heightWas: b.heightWas });
    return Response.json('ask' in got ? { ask: got } : { done: got }, { headers: { 'cache-control': 'no-store' } });
  } catch (e) {
    if (e instanceof CastFailed) return Response.json({ error: e.message, details: e.details }, { status: e.status, headers: { 'cache-control': 'no-store' } });
    return failure(e);
  }
}
