// GET /api/experiments → {root, items: ExperimentRow[] newest first, note?} (src/server/experiments.ts). Never 5xx for
// a missing or slow folder: the list is empty and the note says why.
import { connection } from 'next/server';
import { listExperiments } from '@/server/experiments';
import { withWaiting } from '@/server/experimentAsks';

// Each row also says how many asking cards of its film wait for the user on it (`waiting`).
export async function GET() {
  await connection();
  const list = await listExperiments();
  return Response.json({ ...list, items: await withWaiting(list.items) }, { headers: { 'cache-control': 'no-store' } });
}
