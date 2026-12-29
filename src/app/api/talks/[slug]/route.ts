// GET /api/talks/<slug> → TalkView (src/lib/talk.ts): all the talk page shows. A look also closes a recording that nobody ended.
import { connection } from 'next/server';
import { answer } from '@/server/talks/answer';
import { viewOf } from '@/server/talks/pieces';

export async function GET(_req: Request, { params }: RouteContext<'/api/talks/[slug]'>): Promise<Response> {
  await connection();
  const { slug } = await params;
  return answer(slug, () => viewOf(slug));
}
