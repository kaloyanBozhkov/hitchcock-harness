// POST {edits: [{scene, index, kind, part?, old, new, op?, speaker?, seconds?}], base: {version, fingerprint}, dryRun?, notify?} →
// the user's edits to the script's words, and the lines and directions they added or cut (op), saved as its next version (src/server/actions/script.ts). 409 when the script is locked, or when
// script.md changed since the page read it: then the body carries `clash`, the newer text and each edit's place in it.
import { connection } from 'next/server';
import { DRIVE_MISSING, driveConnected } from '@/server/actions/film';
import { PickError } from '@/server/actions/pick';
import { saveScript, ScriptClash, type ScriptBase, lockScript } from '@/server/actions/script';
import { isMock } from '@/fixtures/mock';
import { resetStorySample } from '@/fixtures/story';
import { notifyHub } from '@/server/claude/notify';
import { sentItems, storySent } from '@/components/lib/sent';

export async function POST(req: Request, { params }: RouteContext<'/api/films/[film]/script'>): Promise<Response> {
  await connection();
  const { film } = await params;
  let body: Record<string, unknown>;
  try {
    body = (await req.json()) as Record<string, unknown>;
  } catch {
    return Response.json({ error: 'body must be JSON' }, { status: 400 });
  }
  // sample data only: the tests put a sample's story and script back as they were ({reset: true})
  if (body.reset === true) {
    if (!isMock() || process.env.NODE_ENV === 'production' || !resetStorySample(film)) return Response.json({ error: 'only a sample film can be reset, under sample data' }, { status: 403 });
    return Response.json({ ok: true, reset: film });
  }
  if (!isMock() && !(await driveConnected())) return Response.json({ error: DRIVE_MISSING }, { status: 503 });
  try {
    if (typeof body.lock === 'string') {
      const r = await lockScript(body.lock, film, { dryRun: body.dryRun === true });
      // the script's item leaves the film's count of "Waiting for you" (the sidebar's white dot) at once, and stays out
      // while Alma records the lock (lib/sent.ts storySent); so do Alma's cards that asked for it, answered by the press
      if (!r.dryRun) notifyHub().userActed(film, [storySent('script', r.version), ...sentItems(r.answered.map((card) => ({ label: card, answer: { card } })), () => undefined)]);
      return Response.json(r, { headers: { 'cache-control': 'no-store' } });
    }
    // notify: false when the save goes with the user's message to Alma, which says it itself (one turn, not two)
    const r = await saveScript({ edits: body.edits, base: body.base as ScriptBase }, film, { dryRun: body.dryRun === true, notify: body.notify !== false });
    return Response.json(r, { headers: { 'cache-control': 'no-store' } });
  } catch (e) {
    if (e instanceof ScriptClash) return Response.json({ error: e.message, clash: e.clash }, { status: 409 });
    if (e instanceof PickError) return Response.json({ error: e.message }, { status: e.status });
    return Response.json({ error: e instanceof Error ? e.message : String(e) }, { status: 500 });
  }
}
