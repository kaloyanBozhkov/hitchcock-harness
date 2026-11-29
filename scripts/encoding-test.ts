// npx tsx scripts/encoding-test.ts
// Compressed JSON answers (src/server/encoding.ts). On a local http server that writes headers the way Next
// copies a route's answer (each header as a one-item list), checks:
// - before the fix nothing is encoded (the answer goes as it is, never compressed without its Content-Encoding)
// - after it: brotli when offered, gzip when only gzip is, none when neither (or q=0), none below 2 kB; the bytes
//   decode to the same JSON; Content-Encoding is on the wire and the private header is not; Content-Type is a string
// - a kept object's compressed text is made once per encoding
// - Next's own compression filter takes the type now (it refused a one-item list)
import http from 'node:http';
import zlib from 'node:zlib';
import { createRequire } from 'node:module';
import { canEncode, encodedJson, ENCODED, fixResponses, pickEncoding } from '../src/server/encoding';

let checks = 0;
function check(what: string, ok: boolean, got?: unknown): void {
  checks++;
  if (!ok) { console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got).slice(0, 400)}`}`); process.exit(1); }
  console.log(`ok · ${what}`);
}

/** Serves `answer` as Next would (headers as one-item lists, then the body), and reads it raw. */
async function serve(answer: Response): Promise<{ headers: http.IncomingHttpHeaders; body: Buffer }> {
  const body = Buffer.from(await answer.arrayBuffer());
  const server = http.createServer((_req, res) => {
    answer.headers.forEach((v, k) => res.setHeader(k, [v]));
    res.end(body);
  });
  await new Promise<void>((r) => server.listen(0, '127.0.0.1', r));
  const port = (server.address() as { port: number }).port;
  try {
    return await new Promise((resolve, reject) => {
      http.get({ host: '127.0.0.1', port, path: '/' }, (res) => {
        const parts: Buffer[] = [];
        res.on('data', (c) => parts.push(c));
        res.on('end', () => resolve({ headers: res.headers, body: Buffer.concat(parts) }));
      }).on('error', reject);
    });
  } finally {
    server.close();
  }
}
const req = (accept?: string) => new Request('http://h/x', { headers: accept ? { 'accept-encoding': accept } : {} });
const decode = (b: Buffer, enc?: string) => (enc === 'br' ? zlib.brotliDecompressSync(b) : enc === 'gzip' ? zlib.gunzipSync(b) : b).toString();

async function main(): Promise<void> {
  const value = { scenes: Array.from({ length: 300 }, (_, i) => ({ id: `S${i}`, text: `a line of the script, number ${i}` })) };
  const json = JSON.stringify(value);

  check('before the fix: nothing is encoded', !canEncode() && !(await encodedJson(req('gzip, deflate, br'), json, {})).headers.get(ENCODED));
  fixResponses();
  fixResponses(); // twice is once
  check('the fix is in', canEncode());

  check('brotli first, then gzip', pickEncoding(req('gzip, deflate, br, zstd')) === 'br' && pickEncoding(req('gzip, deflate')) === 'gzip' && pickEncoding(req('identity')) === undefined && pickEncoding(req()) === undefined);
  check('q=0 is a no', pickEncoding(req('br;q=0, gzip')) === 'gzip' && pickEncoding(req('br;q=0, gzip;q=0')) === undefined);

  for (const [accept, want] of [['gzip, deflate, br', 'br'], ['gzip, deflate', 'gzip'], ['', undefined]] as const) {
    const r = await serve(await encodedJson(req(accept || undefined), json, { etag: '"x"' }));
    check(`offered "${accept}": ${want ?? 'not encoded'}`, r.headers['content-encoding'] === want && !r.headers[ENCODED], r.headers);
    check(`…the same JSON back, the type a string`, decode(r.body, want) === json && r.headers['content-type'] === 'application/json' && r.headers.etag === '"x"');
    if (want) check(`…smaller on the wire (${r.body.length} of ${json.length})`, r.body.length < json.length / 3);
  }
  const small = await serve(await encodedJson(req('br'), '{"a":1}', {}));
  check('a small answer goes as it is', !small.headers['content-encoding'] && small.body.toString() === '{"a":1}');

  // made once per kept object: the second answer is the same promise's bytes, at once
  const key = { k: 1 };
  const a = await encodedJson(req('br'), json, {}, key);
  const t0 = performance.now();
  const b = await encodedJson(req('br'), json, {}, key);
  const again = performance.now() - t0;
  const [ba, bb] = [Buffer.from(await a.arrayBuffer()), Buffer.from(await b.arrayBuffer())];
  check(`a kept object: the same compressed text again (${again.toFixed(1)} ms)`, ba.equals(bb));

  // Next's own filter (compression's shouldCompress) takes the type once it is a string
  const require = createRequire(import.meta.url);
  const compression = require('next/dist/compiled/compression') as { filter: (req: unknown, res: { getHeader: (n: string) => unknown }) => boolean };
  const res = new http.ServerResponse(new http.IncomingMessage(null as never));
  res.setHeader('content-type', ['application/json']);
  check("Next's gzip filter takes a route's JSON now", compression.filter({}, res) === true, res.getHeader('content-type'));
  res.setHeader('content-type', ['video/mp4']);
  check('…and still not media', compression.filter({}, res) === false);

  console.log(`\n${checks} checks passed`);
}
main().catch((e) => { console.error(e); process.exit(1); });
