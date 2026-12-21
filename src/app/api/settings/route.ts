// GET → SettingsInfo (src/server/settings.ts): the login, the folders, the services by key name, the
// defaults and the tunnel. Read-only; changes go through the Settings thread with Alma. ?fresh=1 reads Blender's facts
// again rather than taking them from their ten-minute keep (the Blender row's Check button).
import { connection } from 'next/server';
import { readSettings } from '@/server/settings';

export async function GET(req: Request): Promise<Response> {
  await connection();
  const fresh = new URL(req.url).searchParams.get('fresh') === '1';
  return Response.json(await readSettings({ fresh }), { headers: { 'cache-control': 'no-store' } });
}
