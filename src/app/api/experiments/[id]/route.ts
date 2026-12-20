// GET /api/experiments/<id> → {root, id, experiment?, broken?, present: {<file>: true|false}}: one experiment as its
// experiment.json says, and which of the files it names are in its folder. Read-only. A name that is not a folder's: 400.
import { connection } from 'next/server';
import { readExperiment, validId } from '@/server/experiments';

export async function GET(_req: Request, { params }: RouteContext<'/api/experiments/[id]'>): Promise<Response> {
  await connection();
  const { id } = await params;
  // a name that cannot be a folder of the experiments (a slash, "..") is refused before anything is read
  if (!validId(id)) return Response.json({ error: 'not an experiments name' }, { status: 400 });
  return Response.json(await readExperiment(id), { headers: { 'cache-control': 'no-store' } });
}
