// GET /api/universes → {universes, broken, styles: [{id, name}]} (src/server/library/universes.ts): the owner's universes, those whose file
// cannot be read, and what the styles are called.
// POST {name, style?, characters?} → 201 {universe}: a new one (workshop/actions.ts, which runs the studio's universe.py).
// The owner's own click, as every button of the Workshop (workshop/click.ts): 403 without a page's own headers. 400 a bad field · 409 the
// sample server · 422 universe.py's refusal, in its words · 503 no library.
import { connection } from 'next/server';
import { isMock } from '@/fixtures/mock';
import { readUniverses } from '@/server/library/universes';
import { newUniverse } from '@/server/workshop/actions';
import { notAClick } from '@/server/workshop/click';
import { failure } from '@/server/workshop/failure';
import { modelStyles } from '@/server/workshop/view';

export async function GET(): Promise<Response> {
  await connection();
  const [read, styles] = await Promise.all([readUniverses(), modelStyles()]);
  return Response.json({ ...read, styles: styles.map(({ id, name }) => ({ id, name })) }, { headers: { 'cache-control': 'no-store' } });
}

export async function POST(req: Request): Promise<Response> {
  await connection();
  const no = notAClick(req.headers);
  if (no) return Response.json({ error: no }, { status: 403 });
  if (isMock()) return Response.json({ error: 'the sample server makes no universes' }, { status: 409 });
  const body = (await req.json().catch(() => undefined)) as Record<string, unknown> | undefined;
  if (!body || typeof body !== 'object') return Response.json({ error: 'body must be JSON' }, { status: 400 });
  try {
    return Response.json(await newUniverse(body), { status: 201 });
  } catch (e) {
    return failure(e);
  }
}
