// npx tsx scripts/media-length-test.ts
// A file's answer says its length (src/server/encoding.ts LENGTH, src/app/api/media/route.ts).
// Next drops a route answer's Content-Length (send-response.js) and pipes the body, so a video's range answer (206) went
// chunked with no length. On a local http server that copies the headers and streams the body as Next does, checks:
// - before the fix: chunked, no Content-Length (what the review saw on /api/media)
// - after it: Content-Length is the body's length and there is no Transfer-Encoding; the private header is not on the
//   wire; Content-Range and the status 206 stay as given
import http from 'node:http';
import { canEncode, fixResponses, lengthHeaders, LENGTH } from '../src/server/encoding';

let checks = 0;
function check(what: string, ok: boolean, got?: unknown): void {
  checks++;
  if (!ok) { console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got).slice(0, 400)}`}`); process.exit(1); }
  console.log(`ok · ${what}`);
}

const FORBIDDEN = ['content-length', 'content-encoding', 'transfer-encoding'];

/** Serves `answer` as Next 16 does (send-response.js: those three headers dropped, the rest appended, the body piped in
 *  pieces), and reads it raw. */
async function serve(answer: Response): Promise<{ status: number; headers: http.IncomingHttpHeaders; body: Buffer }> {
  const body = Buffer.from(await answer.arrayBuffer());
  const server = http.createServer((_req, res) => {
    res.statusCode = answer.status;
    answer.headers.forEach((v, k) => { if (!FORBIDDEN.includes(k)) res.appendHeader(k, v); });
    res.write(body.subarray(0, 100));
    setTimeout(() => res.end(body.subarray(100)), 10);
  });
  await new Promise<void>((r) => server.listen(0, '127.0.0.1', r));
  const port = (server.address() as { port: number }).port;
  try {
    return await new Promise((resolve, reject) => {
      http.get({ host: '127.0.0.1', port, path: '/' }, (res) => {
        const parts: Buffer[] = [];
        res.on('data', (c) => parts.push(c));
        res.on('end', () => resolve({ status: res.statusCode ?? 0, headers: res.headers, body: Buffer.concat(parts) }));
      }).on('error', reject);
    });
  } finally {
    server.close();
  }
}

const bytes = Buffer.alloc(1000, 7);
const range = () => new Response(new Uint8Array(bytes), { status: 206, headers: { 'content-type': 'video/mp4', 'accept-ranges': 'bytes', 'content-range': 'bytes 0-999/5000', ...lengthHeaders(bytes.length) } });

async function main(): Promise<void> {
  check('before the fix no private header is made', !canEncode() && !(LENGTH in lengthHeaders(5)));
  let r = await serve(range());
  check('before: a range answer goes chunked with no length (as the review saw)', r.headers['transfer-encoding'] === 'chunked' && r.headers['content-length'] === undefined, r.headers);

  fixResponses();
  r = await serve(range());
  check('after: 206 with Content-Length 1000 and no chunking', r.status === 206 && r.headers['content-length'] === '1000' && r.headers['transfer-encoding'] === undefined, r.headers);
  check('…the body whole', r.body.length === 1000 && r.body.equals(bytes));
  check('…Content-Range and Accept-Ranges as given', r.headers['content-range'] === 'bytes 0-999/5000' && r.headers['accept-ranges'] === 'bytes');
  check('…and the private header is not on the wire', r.headers[LENGTH] === undefined, Object.keys(r.headers));
  console.log(`\nmedia-length-test: ${checks} checks passed`);
}
main().catch((e) => { console.error(e); process.exit(1); });
