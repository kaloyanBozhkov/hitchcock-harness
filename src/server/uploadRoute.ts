// The answers of an upload route, shared by a film's (/api/films/<film>/upload, its thread's files) and the New film
// form's (/api/films/new/upload?p=<form id>, the pending files of a film not made yet). `thread` is checked by the
// route: a film slug, or pendingThread(id).
import { promises as fs } from 'node:fs';
import { cutMessage, dropUpload, receivePart, saveUpload, TOO_BIG, UPLOAD_MAX, UploadError, uploadPath, uploadType } from './uploads';

const int = (v: string | null): number => (v !== null && /^\d{1,12}$/.test(v) ? Number(v) : NaN);

export async function postUpload(req: Request, thread: string): Promise<Response> {
  const h = req.headers;
  const declared = h.get('content-length');
  const sent = declared === null ? undefined : Number(declared);
  const id = h.get('x-upload-id');
  if (sent !== undefined && sent > UPLOAD_MAX) return Response.json({ error: TOO_BIG }, { status: 413 });
  if (id !== null && int(h.get('x-upload-size')) > UPLOAD_MAX) return Response.json({ error: TOO_BIG }, { status: 413 });
  let name = '';
  try { name = decodeURIComponent(h.get('x-file-name') ?? ''); } catch { /* a name that is not URI-encoded: it gets "pasted" */ }
  const type = h.get('content-type') ?? '';
  const bytes = new Uint8Array(await req.arrayBuffer());
  try {
    if (id !== null) {
      if (sent === undefined) return Response.json({ error: 'a part must say its length' }, { status: 411 });
      const part = { id, index: int(h.get('x-upload-part')), count: int(h.get('x-upload-parts')), offset: int(h.get('x-upload-offset')), size: int(h.get('x-upload-size')), sha256: h.get('x-upload-sha256') ?? undefined, name, type };
      const r = await receivePart(thread, part, bytes, sent);
      return Response.json(r, { status: 'file' in r ? 201 : 200 });
    }
    if (!bytes.length) return Response.json({ error: 'the file is empty' }, { status: 400 });
    if (bytes.length > UPLOAD_MAX) return Response.json({ error: TOO_BIG }, { status: 413 });
    // the proxy keeps only the first 10 MB of a body: a file sent whole must have come whole
    if (sent !== undefined && bytes.length !== sent) return Response.json({ error: cutMessage(name, bytes.length, sent) }, { status: 400 });
    return Response.json(await saveUpload(thread, name, type, bytes), { status: 201 });
  } catch (e) {
    if (e instanceof UploadError) return Response.json({ error: e.message }, { status: e.status });
    return Response.json({ error: e instanceof Error ? e.message : String(e) }, { status: 500 });
  }
}

export async function deleteUpload(req: Request, thread: string): Promise<Response> {
  await dropUpload(thread, new URL(req.url).searchParams.get('id') ?? '');
  return new Response(null, { status: 204 });
}

export async function getUpload(req: Request, thread: string): Promise<Response> {
  const file = new URL(req.url).searchParams.get('f') ?? '';
  const p = uploadPath(thread, file);
  if (!p) return new Response('not found', { status: 404 });
  try {
    const body = await fs.readFile(p);
    // an SVG or HTML file must not run as a page of the harness: everything that is not a plain picture downloads
    const type = uploadType(file);
    const inline = /^image\/(png|jpeg|webp|gif)$/.test(type);
    return new Response(new Uint8Array(body), { headers: { 'content-type': inline ? type : 'application/octet-stream', 'content-length': String(body.length), 'cache-control': 'private, max-age=86400', 'x-content-type-options': 'nosniff', ...(inline ? {} : { 'content-disposition': 'attachment' }) } });
  } catch {
    return new Response('not found', { status: 404 });
  }
}
