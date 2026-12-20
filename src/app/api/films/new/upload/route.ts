// The New film form's attached files: the film does not exist yet, so they wait under
// harness/uploads/.new/<p>/, <p> the form's own id (letters, digits and dashes), and go into the film's refs/ at Start
// (startFilm, adoptPending). The same answers as a film's upload route (src/server/uploadRoute.ts):
// POST ?p=<form id> → the kept file, or {received} for a part · DELETE ?p=&id=<upload id> → drops an unfinished
// upload in parts; ?p=&f=<file> → takes a kept file back out (its chip removed) · GET ?p=&f=<file> → the file back.
import { connection } from 'next/server';
import { dropPendingFile, pendingThread } from '@/server/uploads';
import { deleteUpload, getUpload, postUpload } from '@/server/uploadRoute';

const threadOf = (req: Request): { id: string; thread?: string } => {
  const id = new URL(req.url).searchParams.get('p') ?? '';
  return { id, thread: pendingThread(id) };
};

export async function POST(req: Request): Promise<Response> {
  await connection();
  const { thread } = threadOf(req);
  if (!thread) return Response.json({ error: 'bad form id' }, { status: 400 });
  return postUpload(req, thread);
}

export async function DELETE(req: Request): Promise<Response> {
  await connection();
  const { id, thread } = threadOf(req);
  if (!thread) return Response.json({ error: 'bad form id' }, { status: 400 });
  const f = new URL(req.url).searchParams.get('f');
  if (f !== null) { await dropPendingFile(id, f); return new Response(null, { status: 204 }); }
  return deleteUpload(req, thread);
}

export async function GET(req: Request): Promise<Response> {
  await connection();
  const { thread } = threadOf(req);
  if (!thread) return new Response('not found', { status: 404 });
  return getUpload(req, thread);
}
