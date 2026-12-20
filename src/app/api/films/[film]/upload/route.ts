// POST (the file's bytes as the body; X-File-Name, URI-encoded; Content-Type) → {file, name, path, type, size}:
//   a file pasted, dropped or attached in Alma's message box, kept under harness/uploads/<film>/.
//   With X-Upload-Id, X-Upload-Part (from 0), X-Upload-Parts, X-Upload-Offset, X-Upload-Size and X-Upload-Sha256
//   (optional) the body is one part of a larger file (the page sends 4 MB parts: the request proxy keeps only the
//   first 10 MB of a body); every part but the last answers {received}, the last the kept file.
//   Either way what arrived must be what was sent, or nothing is kept and the answer says so.
// DELETE ?id=<upload id> → drops an unfinished upload in parts.
// GET ?f=<file> → the file back, for its thumbnail in the box and in the thread.
// (The answers themselves: src/server/uploadRoute.ts, shared with the New film form's /api/films/new/upload.)
import { connection } from 'next/server';
import { validFilm } from '@/server/claude/thread';
import { deleteUpload, getUpload, postUpload } from '@/server/uploadRoute';

export async function POST(req: Request, { params }: RouteContext<'/api/films/[film]/upload'>): Promise<Response> {
  await connection();
  const { film } = await params;
  if (!validFilm(film)) return Response.json({ error: 'unknown film' }, { status: 404 });
  return postUpload(req, film);
}

export async function DELETE(req: Request, { params }: RouteContext<'/api/films/[film]/upload'>): Promise<Response> {
  await connection();
  const { film } = await params;
  if (!validFilm(film)) return Response.json({ error: 'unknown film' }, { status: 404 });
  return deleteUpload(req, film);
}

export async function GET(req: Request, { params }: RouteContext<'/api/films/[film]/upload'>): Promise<Response> {
  await connection();
  const { film } = await params;
  if (!validFilm(film)) return new Response('not found', { status: 404 });
  return getUpload(req, film);
}
