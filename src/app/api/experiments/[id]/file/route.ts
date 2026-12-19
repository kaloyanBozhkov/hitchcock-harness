// GET /api/experiments/<id>/file?f=<path inside the experiment's folder> → the file, as /api/media sends one (HTTP
// Range, &w= thumbnails). Only files inside that folder: `..`, absolute paths and links leading out are refused.
import { connection } from 'next/server';
import { resolveExperimentFile } from '@/server/experiments';
import { mediaFailure, sendResolved } from '@/server/sendMedia';

export async function GET(req: Request, { params }: RouteContext<'/api/experiments/[id]/file'>): Promise<Response> {
  await connection();
  const { id } = await params;
  const url = new URL(req.url);
  try {
    return await sendResolved(req, url, await resolveExperimentFile(id, url.searchParams.get('f')));
  } catch (e) {
    return mediaFailure(e);
  }
}
