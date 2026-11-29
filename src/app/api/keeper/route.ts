// Alma's keeper (docs/keeper.md). GET → its status ({on: false} when HARNESS_KEEPER is not set): pid, boot, clients,
// restartPending, each film's session state. POST {"restart": "when-idle"} → it exits once every Alma is idle (the next
// request starts a fresh one with the code as it is now); {"restart": "cancel"} takes that back.
import { connection } from 'next/server';
import { viaKeeper } from '@/server/claude/almas';
import { keeperClient } from '@/server/keeper/client';

export async function GET() {
  await connection();
  if (!viaKeeper()) return Response.json({ on: false });
  try {
    return Response.json({ on: true, ...((await keeperClient().call('status')) as object) }, { headers: { 'cache-control': 'no-store' } });
  } catch (e) {
    return Response.json({ on: true, reachable: false, error: e instanceof Error ? e.message : String(e) }, { status: 503 });
  }
}

export async function POST(req: Request) {
  await connection();
  if (!viaKeeper()) return Response.json({ error: 'HARNESS_KEEPER is not set: Alma runs inside the web app' }, { status: 409 });
  const b = ((await req.json().catch(() => ({}))) ?? {}) as { restart?: unknown };
  if (b.restart !== 'when-idle' && b.restart !== 'cancel') return Response.json({ error: 'The body must be {"restart": "when-idle"} or {"restart": "cancel"}.' }, { status: 400 });
  try {
    return Response.json(await keeperClient().call('restartWhenIdle', undefined, { on: b.restart === 'when-idle' }));
  } catch (e) {
    return Response.json({ error: e instanceof Error ? e.message : String(e) }, { status: 503 });
  }
}
