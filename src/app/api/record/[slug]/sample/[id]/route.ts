// GET /api/record/<film>/sample/<voice>: a few seconds in one of the voice box's voices (src/server/record/voices.ts), from the studio's
// own folder. Only a voice that voices.json names; nothing else opens a file there.
import { promises as fs } from 'node:fs';
import { connection } from 'next/server';
import { filmTarget } from '@/server/actions/film';
import { MediaError } from '@/server/media';
import { sampleOf } from '@/server/record/voices';
import { mediaFailure, sendResolved } from '@/server/sendMedia';

export async function GET(req: Request, { params }: RouteContext<'/api/record/[slug]/sample/[id]'>): Promise<Response> {
  await connection();
  const { slug, id } = await params;
  const film = await filmTarget(slug).catch(() => undefined);
  const abs = film && await sampleOf(film, id);
  const stat = abs && await fs.stat(abs).catch(() => undefined);
  if (!abs || !stat) return mediaFailure(new MediaError(404, 'no such voice'));
  try {
    return await sendResolved(req, new URL(req.url), { abs, real: abs, stat, type: 'audio/wav' });
  } catch (e) {
    return mediaFailure(e);
  }
}
