// GET /api/experiments/<id> → {root, id, experiment?, broken?, present: {<file>: true|false}}: one experiment as its
// experiment.json says, and which of the files it names are in its folder. Read-only.
import { connection } from 'next/server';
import { readExperiment } from '@/server/experiments';

export async function GET(_req: Request, { params }: RouteContext<'/api/experiments/[id]'>): Promise<Response> {
  await connection();
  const { id } = await params;
  return Response.json(await readExperiment(id), { headers: { 'cache-control': 'no-store' } });
}
