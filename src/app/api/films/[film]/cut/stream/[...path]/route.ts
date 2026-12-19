// The files of the phone's cut stream (src/server/edit/stream.ts), as Safari's own HLS player asks for them:
//   <sid>/index.m3u8, <sid>/video.m3u8   the playlists of one stream (the master: the picture and the sound rendition)
//   p/<key>/<from>.m4s                   a piece, its clock moved to frame <from> of the cut
//   i/<sha>.mp4                          the pieces' init part
//   a/<key>.m3u8, a/<key>.mp4            the sound of a cut: its playlist (byte ranges) and its one file
// Everything is named by what it holds, so it never changes: cached hard by the browser (bytes on the wire count on a
// slow link). HTTP Range on every file.
import { promises as fs } from 'node:fs';
import { connection } from 'next/server';
import { isMock } from '@/fixtures/mock';
import { lengthHeaders } from '@/server/encoding';
import { routeFilm } from '@/server/edit/http';
import { streamFile, streamPlaylist } from '@/server/edit/stream';

type Ctx = { params: Promise<{ film: string; path: string[] }> };
const FOREVER = 'private, max-age=31536000, immutable';
const notFound = () => new Response('not found', { status: 404, headers: { 'cache-control': 'no-store' } });

export async function GET(req: Request, ctx: Ctx): Promise<Response> {
  await connection();
  if (isMock()) return notFound();
  try {
    const { film: slug, path: parts } = await ctx.params;
    const film = await routeFilm(slug);
    if (parts.length === 2 && (parts[1] === 'index.m3u8' || parts[1] === 'video.m3u8') && /^[0-9a-f]{20}$/.test(parts[0])) {
      const text = await streamPlaylist(film, parts[0], parts[1]);
      if (!text) return notFound();
      return send(req, new TextEncoder().encode(text), 'application/vnd.apple.mpegurl', `"${parts[0]}-${parts[1]}"`);
    }
    let f: Awaited<ReturnType<typeof streamFile>>;
    if (parts[0] === 'p' && parts.length === 3) f = await streamFile(film, 'p', parts[1], Number(/^(\d+)\.m4s$/.exec(parts[2])?.[1] ?? NaN));
    else if ((parts[0] === 'i' || parts[0] === 'a') && parts.length === 2) f = await streamFile(film, parts[0], parts[1]);
    if (!f) return notFound();
    const bytes = f.bytes ?? new Uint8Array(await fs.readFile(f.file!).catch(() => Buffer.alloc(0)));
    if (!bytes.length) return notFound();
    return send(req, bytes, f.type, `"${parts.join('-')}"`);
  } catch {
    return notFound();
  }
}

/** The bytes whole, or the range asked for. */
function send(req: Request, bytes: Uint8Array, type: string, etag: string): Response {
  const base: Record<string, string> = { 'content-type': type, 'cache-control': FOREVER, 'accept-ranges': 'bytes', etag };
  if (req.headers.get('if-none-match') === etag) return new Response(null, { status: 304, headers: base });
  const size = bytes.length;
  const range = req.headers.get('range');
  const m = range ? /^bytes=(\d*)-(\d*)$/.exec(range.trim()) : null;
  if (range && (!m || (!m[1] && !m[2]))) return new Response(null, { status: 416, headers: { ...base, 'content-range': `bytes */${size}` } });
  if (m) {
    const start = m[1] ? Number(m[1]) : Math.max(0, size - Number(m[2]));
    const end = m[1] ? (m[2] ? Math.min(Number(m[2]), size - 1) : size - 1) : size - 1;
    if (start > end || start >= size) return new Response(null, { status: 416, headers: { ...base, 'content-range': `bytes */${size}` } });
    return new Response(bytes.slice(start, end + 1), { status: 206, headers: { ...base, ...lengthHeaders(end - start + 1), 'content-range': `bytes ${start}-${end}/${size}` } });
  }
  return new Response(bytes.slice(), { status: 200, headers: { ...base, ...lengthHeaders(size) } });
}
