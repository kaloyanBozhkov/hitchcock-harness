// Compressed JSON answers (a film state of 1 to 7 MB took seconds over a slow link, a phone or a tailnet, for one).
// Two things stood in the way, under `next dev` and `next start` alike:
// - Next's own compression (gzip) never touched a route handler's answer: Next copies the answer's headers onto the
//   response as one-item lists (Content-Type: ['application/json']), and the compression's filter takes only a string
//   as a type, so it called every route answer "not compressible" (pages, whose type is set as a string, were gzipped).
// - a route handler cannot compress its own answer: Next drops its Content-Encoding header.
// fixResponses() (called once at server start, src/instrumentation.ts) makes a one-item Content-Type a string, so Next's
// gzip works on every JSON route over 1 kB, and turns the private header ENCODED into Content-Encoding, so the largest
// answers (the film state, the thread) send their own brotli (quality 4, else gzip level 4), made once per state.
// Measured on real answers: brotli 4 was the smallest and, on the large states, the fastest (a 1.36 MB state: 283 kB in
// ~14 ms; gzip 6, Next's level, 304 kB in ~50 ms; gzip 4, 320 kB).
// Event streams are never compressed (they say no-transform), and media types are not compressible.
import http from 'node:http';
import zlib from 'node:zlib';
import { promisify } from 'node:util';

export const ENCODED = 'x-hh-content-encoding';
/** Next drops a route answer's Content-Length too (send-response.js, with Content-Encoding), so a file's answer went
 *  chunked with no length: a range answer (206) should say its length (Safari on the phone is strict about its video).
 *  The private header LENGTH becomes Content-Length, as ENCODED becomes Content-Encoding. */
export const LENGTH = 'x-hh-content-length';
/** Below this many characters an answer goes as it is (as Next's own compression does below 1 kB). */
const MIN_CHARS = 2048;

const g = globalThis as unknown as { __hhResponsesFixed?: boolean };

/** Once per server process: one-item Content-Type lists become a string, and ENCODED becomes Content-Encoding. */
export function fixResponses(): void {
  if (g.__hhResponsesFixed) return;
  const proto = http.ServerResponse.prototype as unknown as { setHeader: (name: string, value: unknown) => unknown };
  const set = proto.setHeader;
  proto.setHeader = function setHeader(this: unknown, name: string, value: unknown) {
    const n = typeof name === 'string' ? name.toLowerCase() : '';
    if (n === 'content-type' && Array.isArray(value) && value.length === 1) value = value[0];
    if (n === ENCODED) return set.call(this, 'content-encoding', Array.isArray(value) ? value[0] : value);
    if (n === LENGTH) return set.call(this, 'content-length', Array.isArray(value) ? value[0] : value);
    return set.call(this, name, value);
  };
  g.__hhResponsesFixed = true;
}

/** False until fixResponses ran in this process: an answer is never sent encoded without its Content-Encoding. */
export const canEncode = (): boolean => !!g.__hhResponsesFixed;

/** The headers that give a file's answer its length on the wire: Content-Length (dropped by Next) and, once
 *  fixResponses ran, the private header that becomes it. */
export const lengthHeaders = (n: number): Record<string, string> => ({ 'content-length': String(n), ...(canEncode() ? { [LENGTH]: String(n) } : {}) });

export type Encoding = 'br' | 'gzip';

/** The encoding the request accepts: brotli first (browsers offer it over HTTPS and on localhost), then gzip. */
export function pickEncoding(req: Request): Encoding | undefined {
  const accept = (req.headers.get('accept-encoding') ?? '').toLowerCase();
  const offered = (name: string) => accept.split(',').some((p) => { const [n, q] = p.trim().split(';'); return n.trim() === name && !/q=0(\.0*)?$/.test((q ?? '').trim()); });
  if (offered('br')) return 'br';
  if (offered('gzip')) return 'gzip';
  return undefined;
}

const brotli = promisify(zlib.brotliCompress);
const gzip = promisify(zlib.gzip);

/** The text compressed (on the thread pool: the event loop is not held up). */
export function compress(text: string, enc: Encoding): Promise<Buffer> {
  const buf = Buffer.from(text);
  return enc === 'br'
    ? brotli(buf, { params: { [zlib.constants.BROTLI_PARAM_QUALITY]: 4, [zlib.constants.BROTLI_PARAM_SIZE_HINT]: buf.length, [zlib.constants.BROTLI_PARAM_MODE]: zlib.constants.BROTLI_MODE_TEXT } })
    : gzip(buf, { level: 4 });
}

const kept = new WeakMap<object, Map<Encoding, Promise<Buffer>>>();

/** A JSON answer, compressed when the request accepts it and it is large enough. `key`: the object the text was made
 *  from, when it is kept (a film state): its compressed text is made once per encoding. */
export async function encodedJson(req: Request, text: string, headers: Record<string, string>, key?: object, status = 200): Promise<Response> {
  const enc = canEncode() && text.length >= MIN_CHARS ? pickEncoding(req) : undefined;
  const h: Record<string, string> = { 'content-type': 'application/json', vary: 'Accept-Encoding', ...headers };
  if (!enc) return new Response(text, { status, headers: h });
  let body: Promise<Buffer>;
  if (key) {
    let m = kept.get(key);
    if (!m) kept.set(key, (m = new Map()));
    const made = m.get(enc);
    body = made ?? compress(text, enc);
    if (!made) { m.set(enc, body); body.catch(() => m.delete(enc)); }
  } else body = compress(text, enc);
  return new Response(new Uint8Array(await body), { status, headers: { ...h, [ENCODED]: enc } });
}
