// GET /api/workshop/<id>/voices → {voices: VoiceOption[]} (src/server/workshop/voice.ts): the library's voices, each with why it
// cannot be this character's default voice when it cannot. Read only when the page opens the list.
import { connection } from 'next/server';
import { getModel } from '@/server/library/models';
import { failure } from '@/server/workshop/failure';
import { libraryVoices } from '@/server/workshop/voice';

export async function GET(_req: Request, { params }: RouteContext<'/api/workshop/[id]/voices'>): Promise<Response> {
  await connection();
  const m = await getModel((await params).id);
  if (!m) return Response.json({ error: 'There is no such model in the library' }, { status: 404 });
  try {
    return Response.json({ voices: await libraryVoices(m) }, { headers: { 'cache-control': 'no-store' } });
  } catch (e) {
    return failure(e);
  }
}
