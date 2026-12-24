// GET /api/workshop/<id>/file?f=v2/review/turntable.mp4 → a picture or clip of a model, as /api/media sends one (HTTP
// Range, &w= thumbnails). Only files inside a version or source/: `..`, absolute paths and links leading out are refused.
import { connection } from 'next/server';
import { mediaFailure, sendResolved } from '@/server/sendMedia';
import { resolveModelFile } from '@/server/workshop/view';

export async function GET(req: Request, { params }: RouteContext<'/api/workshop/[id]/file'>): Promise<Response> {
  await connection();
  const { id } = await params;
  const url = new URL(req.url);
  try {
    return await sendResolved(req, url, await resolveModelFile(id, url.searchParams.get('f')));
  } catch (e) {
    return mediaFailure(e);
  }
}
