// GET /api/workshop → WorkshopList (src/server/workshop/view.ts): the library's models, the newest round first.
// POST {name, idea, style, height, start?, from?, pending?, attachments?} → 201 {view, untold?}: a new model, by hand unless
// start says generate or refine (workshop/actions.ts).
// PUT {on, name} → {on, name}: the switch "Let my assistant approve for me" (workshop/assistant.ts), logged, let through or refused.
// The owner's own click, as every button of the Workshop (workshop/click.ts): 403 without a page's own headers.
// 400 a bad field · 409 nothing can be made now, or an attached file is gone · 422 model.py's refusal, or a prop · 503 no library.
import { connection } from 'next/server';
import { isMock } from '@/fixtures/mock';
import { newModel, parseNewModel, switchAssistant } from '@/server/workshop/actions';
import { logApproval, notAClick, originOf } from '@/server/workshop/click';
import { failure } from '@/server/workshop/failure';
import { workshopList } from '@/server/workshop/view';

export async function GET(): Promise<Response> {
  await connection();
  return Response.json(await workshopList(), { headers: { 'cache-control': 'no-store' } });
}

export async function POST(req: Request): Promise<Response> {
  await connection();
  const no = notAClick(req.headers);
  if (no) return Response.json({ error: no }, { status: 403 });
  if (isMock()) return Response.json({ error: 'the sample server makes no models' }, { status: 409 });
  const body = (await req.json().catch(() => undefined)) as Record<string, unknown> | undefined;
  if (!body || typeof body !== 'object') return Response.json({ error: 'body must be JSON' }, { status: 400 });
  try {
    return Response.json(await newModel(parseNewModel(body)), { status: 201 });
  } catch (e) {
    return failure(e);
  }
}

export async function PUT(req: Request): Promise<Response> {
  await connection();
  const body = ((await req.json().catch(() => ({}))) ?? {}) as Record<string, unknown>;
  const no = notAClick(req.headers);
  if (no) {
    await logApproval({ model: '', v: null, what: 'assistant', on: body.on === true, name: String(body.name ?? '').slice(0, 100), decision: 'refused', why: no, origin: originOf(req.headers) }).catch(() => undefined);
    return Response.json({ error: no }, { status: 403 });
  }
  if (isMock()) return Response.json({ error: 'the sample server changes nothing' }, { status: 409 });
  try {
    return Response.json(await switchAssistant(body.on, body.name, req.headers), { headers: { 'cache-control': 'no-store' } });
  } catch (e) {
    return failure(e);
  }
}
