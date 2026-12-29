// GET /api/talks/<slug>/sound/<P02-1>: a recording of a talk, in ranges (server/sendMedia.ts). Only one that is in the talk's own list;
// what is still on its way, or was set aside, has no address.
import { promises as fs } from 'node:fs';
import { connection } from 'next/server';
import { contentTypeOf } from '@/server/media';
import { mediaFailure, sendResolved } from '@/server/sendMedia';
import { answer } from '@/server/talks/answer';
import { soundFile } from '@/server/talks/pieces';

export async function GET(req: Request, { params }: RouteContext<'/api/talks/[slug]/sound/[id]'>): Promise<Response> {
  await connection();
  const { slug, id } = await params;
  return answer(`${slug}, ${id}`, async () => {
    const abs = await soundFile(slug, id);
    try { return await sendResolved(req, new URL(req.url), { abs, real: abs, stat: await fs.stat(abs), type: contentTypeOf(abs)! }); }
    catch (e) { return mediaFailure(e); }
  });
}
