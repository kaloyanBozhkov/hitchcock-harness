// GET /api/record/<film>/preview/<key>/before.wav | after.wav: a recording before and after its edit (src/server/record/hear.ts), from
// the app's harness folder. Only one that was made for this film, by the key its page was given; nothing else opens a file there.
import { promises as fs } from 'node:fs';
import { connection } from 'next/server';
import { MediaError } from '@/server/media';
import { filmTarget } from '@/server/actions/film';
import { previewOf } from '@/server/record/hear';
import { mediaFailure, sendResolved } from '@/server/sendMedia';

export async function GET(req: Request, { params }: RouteContext<'/api/record/[slug]/preview/[key]/[name]'>): Promise<Response> {
  await connection();
  const { slug, key, name } = await params;
  const film = await filmTarget(slug).catch(() => undefined);
  const abs = film && await previewOf(film, key, name);
  const stat = abs && await fs.stat(abs).catch(() => undefined);
  if (!abs || !stat) return mediaFailure(new MediaError(404, 'no such sound'));
  try {
    return await sendResolved(req, new URL(req.url), { abs, real: abs, stat, type: 'audio/wav' });
  } catch (e) {
    return mediaFailure(e);
  }
}
