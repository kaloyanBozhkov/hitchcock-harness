// GET /api/library/moments → { moments, broken } (src/server/library/moments.ts): every moment there is, with its clip's place for the media
// route when it has one. Cards that can't be read are named in `broken`. Nothing here writes.
import { connection } from 'next/server';
import { readMoments } from '@/server/library/moments';

export async function GET(): Promise<Response> {
  await connection();
  return Response.json(await readMoments(), { headers: { 'cache-control': 'no-store' } });
}
