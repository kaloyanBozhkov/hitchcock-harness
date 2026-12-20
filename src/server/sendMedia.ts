// Sending a checked file to the browser: the media route's way (HTTP Range so <video> can seek, ETag, a time limit on
// the first read, &w= thumbnails cached under harness/thumbs/, &download=1), shared by /api/media and the experiments'
// file route. The caller resolves and checks the path; this only sends what it was given.
import { promises as fs } from 'node:fs';
import { Readable } from 'node:stream';
import { etagOf, isImage, isPdf, isVideo, limited, MediaError, thumbnail, THUMB_WIDTHS, type Resolved } from './media';
import { lengthHeaders } from './encoding';

const CACHE = 'private, max-age=3600';

export async function sendResolved(req: Request, url: URL, r: Resolved): Promise<Response> {
  const w = Number(url.searchParams.get('w') || 0);
  if (w) {
    if (!isImage(r.real) && !isVideo(r.real) && !isPdf(r.real)) throw new MediaError(415, 'no thumbnail for this kind of file');
    const width = THUMB_WIDTHS.find((x) => x >= w) ?? THUMB_WIDTHS[THUMB_WIDTHS.length - 1];
    const t = Math.max(0, Number(url.searchParams.get('t') ?? 0.5) || 0);
    const etag = etagOf(r, `-w${width}${isVideo(r.real) ? `-t${t}` : ''}`);
    if (req.headers.get('if-none-match') === etag) return new Response(null, { status: 304, headers: { etag, 'cache-control': CACHE } });
    const th = await thumbnail(r, width, t);
    const body = await fs.readFile(th.file);
    return new Response(new Uint8Array(body), {
      headers: {
        'content-type': 'image/webp', ...lengthHeaders(body.length), etag, 'cache-control': CACHE,
        'x-media-size': `${th.srcWidth}x${th.srcHeight}`, 'access-control-expose-headers': 'x-media-size',
      },
    });
  }

  const etag = etagOf(r, url.searchParams.get('download') ? '-dl' : '');
  const base: Record<string, string> = { 'content-type': r.type, etag, 'cache-control': CACHE, 'accept-ranges': 'bytes', 'last-modified': r.stat.mtime.toUTCString() };
  if (url.searchParams.get('download')) base['content-disposition'] = `attachment; filename*=UTF-8''${encodeURIComponent(r.abs.split('/').pop() ?? 'video.mp4')}`;
  if (req.headers.get('if-none-match') === etag) return new Response(null, { status: 304, headers: base });
  const size = r.stat.size;
  let start = 0;
  let end = size - 1;
  let partial = false;
  const range = req.headers.get('range');
  if (range && (!req.headers.get('if-range') || req.headers.get('if-range') === etag)) {
    const m = /^bytes=(\d*)-(\d*)$/.exec(range.trim());
    if (!m || (!m[1] && !m[2])) return new Response(null, { status: 416, headers: { ...base, 'content-range': `bytes */${size}` } });
    if (m[1]) {
      start = Number(m[1]);
      end = m[2] ? Math.min(Number(m[2]), size - 1) : size - 1;
    } else {
      start = Math.max(0, size - Number(m[2]));
    }
    if (start > end || start >= size) return new Response(null, { status: 416, headers: { ...base, 'content-range': `bytes */${size}` } });
    partial = true;
  }
  // open and read the first bytes under a time limit: a cloud-drive file still syncing refuses here, not mid-stream
  const fh = await limited(fs.open(r.real, 'r'));
  try {
    const probe = Buffer.alloc(Math.min(64 * 1024, end - start + 1));
    if (probe.length) await limited(fh.read(probe, 0, probe.length, start));
  } catch (e) {
    await fh.close().catch(() => undefined);
    throw e;
  }
  const stream = fh.createReadStream({ start, end, autoClose: true });
  req.signal.addEventListener('abort', () => stream.destroy());
  const body = Readable.toWeb(stream) as ReadableStream<Uint8Array>;
  // the length on the wire too (Next drops Content-Length: encoding.ts LENGTH)
  const headers = { ...base, ...lengthHeaders(end - start + 1), ...(partial ? { 'content-range': `bytes ${start}-${end}/${size}` } : {}) };
  return new Response(body, { status: partial ? 206 : 200, headers });
}

/** A failure as the media route answers it: the status, the reason, a retry hint on 503. */
export function mediaFailure(e: unknown): Response {
  const err = e instanceof MediaError ? e : new MediaError(500, 'the file could not be read');
  const headers: Record<string, string> = { 'cache-control': 'no-store' };
  if (err.status === 503) headers['retry-after'] = '5';
  return Response.json({ error: err.message, ...(err.status === 503 ? { retry: 'try again in a few seconds' } : {}) }, { status: err.status, headers });
}
