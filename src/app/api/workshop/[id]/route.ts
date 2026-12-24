// GET /api/workshop/<id> → WorkshopView (src/server/workshop/view.ts): one model, its versions with their review sheets.
import { connection } from 'next/server';
import { workshopView } from '@/server/workshop/view';

export async function GET(_req: Request, { params }: RouteContext<'/api/workshop/[id]'>): Promise<Response> {
  await connection();
  const { id } = await params;
  const view = await workshopView(id);
  return view ? Response.json(view, { headers: { 'cache-control': 'no-store' } }) : Response.json({ error: 'There is no such model in the library' }, { status: 404 });
}
