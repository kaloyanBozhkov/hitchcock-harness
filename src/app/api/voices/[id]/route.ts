// GET /api/voices/<voice>: a few seconds in one of the voice box's voices (src/server/record/voices.ts), from the studio's own folder. Only a
// voice that voices.json names; nothing else opens a file there.
import { promises as fs } from 'node:fs';
import { connection } from 'next/server';
import { MediaError } from '@/server/media';
import { sampleOf } from '@/server/record/voices';
import { mediaFailure, sendResolved } from '@/server/sendMedia';

export async function GET(req: Request, { params }: RouteContext<'/api/voices/[id]'>): Promise<Response> {
  await connection();
  const abs = await sampleOf((await params).id);
  const stat = abs && await fs.stat(abs).catch(() => undefined);
  if (!abs || !stat) return mediaFailure(new MediaError(404, 'no such voice'));
  try {
    return await sendResolved(req, new URL(req.url), { abs, real: abs, stat, type: 'audio/wav' });
  } catch (e) {
    return mediaFailure(e);
  }
}
