// What the large JSON answers share: a film state's text and its id, made once per state (the plain read, the stream
// and a 304 all use the same), and the "you have it already" answer (ETag / If-None-Match → 304, no body); a body that
// is sent goes compressed when the browser accepts it (encoding.ts).
import { createHash } from 'node:crypto';
import { encodedJson } from './encoding';

const made = new WeakMap<object, { json: string; id: string }>();

/** The value's JSON and a short hash of it (the stream's frame id and the plain read's ETag): made once per object. */
export function jsonWithId(value: object): { json: string; id: string } {
  let m = made.get(value);
  if (!m) {
    const json = JSON.stringify(value);
    m = { json, id: createHash('sha1').update(json).digest('hex').slice(0, 16) };
    made.set(value, m);
  }
  return m;
}

/** The ids the request says it has (If-None-Match: "a", W/"b"). */
export function idsHeld(req: Request): Set<string> {
  const raw = req.headers.get('if-none-match') ?? '';
  return new Set(raw.split(',').map((s) => s.trim().replace(/^W\//, '').replace(/^"|"$/g, '')).filter(Boolean));
}

/** A JSON answer with an ETag; 304 with no body when the request already holds that same answer; compressed (once per
 *  object) when the request accepts it. */
export async function jsonOrUnchanged(req: Request, value: object, headers: Record<string, string> = {}): Promise<Response> {
  const { json, id } = jsonWithId(value);
  const h = { 'cache-control': 'no-store', etag: `"${id}"`, ...headers };
  if (idsHeld(req).has(id)) return new Response(null, { status: 304, headers: h });
  return encodedJson(req, json, h, value);
}

/** A JSON answer, compressed when the request accepts it (the thread's pieces, other large reads). */
export function jsonAnswer(req: Request, value: unknown, headers: Record<string, string> = {}): Promise<Response> {
  return encodedJson(req, JSON.stringify(value), { 'cache-control': 'no-store', ...headers });
}

/** The length of a wire state's leading `{"updatedAt":"…"` (stateWire.ts puts the time first), 0 when it has none. */
export function stampPrefix(json: string): number {
  if (!json.startsWith('{"updatedAt":"')) return 0;
  const end = json.indexOf('"', 14);
  return end < 0 ? 0 : end + 1;
}
