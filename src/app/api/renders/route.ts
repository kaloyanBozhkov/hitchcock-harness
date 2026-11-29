// GET → the cut renders queued or running in this server process: {busy, pid, running?, waiting, said}. Read-only.
// scripts/swap-live.sh and stop-live.sh ask it before they stop the server (docs/built-app.md).
import { connection } from 'next/server';
import { renderQueueNow, saidOf } from '@/server/edit/render-queue-now';

export async function GET() {
  await connection();
  const q = renderQueueNow();
  return Response.json({ ...q, said: saidOf(q) }, { headers: { 'cache-control': 'no-store' } });
}
