// PUT /api/posts/<id> {caption?, tags?, rev} or {posted: "2027-01-02" | null} → {post} (src/server/library/postActions.ts). The owner's own click, as
// the Workshop's buttons are (workshop/click.ts): 403 without a page's own headers. 400 a bad field · 404 no such post · 409 the sample server ·
// 422 post.py's refusal, in its words · 503 no library.
import { connection } from 'next/server';
import { isMock } from '@/fixtures/mock';
import { changePost } from '@/server/library/postActions';
import { notAClick } from '@/server/workshop/click';
import { failure } from '@/server/workshop/failure';

export async function PUT(req: Request, { params }: RouteContext<'/api/posts/[id]'>): Promise<Response> {
  await connection();
  const no = notAClick(req.headers, 'This is the owner’s own button: it works only from the Posts page, in a browser');
  if (no) return Response.json({ error: no }, { status: 403 });
  if (isMock()) return Response.json({ error: 'the sample server changes no posts' }, { status: 409 });
  const body = (await req.json().catch(() => undefined)) as Record<string, unknown> | undefined;
  if (!body || typeof body !== 'object') return Response.json({ error: 'body must be JSON' }, { status: 400 });
  try {
    return Response.json(await changePost((await params).id, body), { headers: { 'cache-control': 'no-store' } });
  } catch (e) {
    return failure(e);
  }
}
