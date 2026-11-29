// npx tsx scripts/state-same-test.ts
// A state the page already holds is not sent again (src/server/answer.ts, src/server/films/stateStream.ts):
// - the plain read: an ETag, and 304 with no body for If-None-Match with that ETag (W/ and lists too); 200 otherwise
// - the stream opened with ?have=<id> of the state now: an `event: same` frame with the id, no state body
// - the stream never carries the state: opened with another id, or none, a `changed` event with the new id (the page
//   reads the state); a later change of content: `changed` again; a change of the time alone: a `stamp` event naming the
//   id the page holds and the new time, and the page's copy with that time is word for word the server's (same id)
// - a reconnect (Last-Event-ID) holding the state: nothing (no "same" either)
import { jsonOrUnchanged, jsonWithId } from '../src/server/answer';
import { stateSse } from '../src/server/films/stateStream';
import { toWire, withStamp } from '../src/lib/stateWire';

let checks = 0;
function check(what: string, ok: boolean, got?: unknown): void {
  checks++;
  if (!ok) { console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got).slice(0, 400)}`}`); process.exit(1); }
  console.log(`ok · ${what}`);
}
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

/** Opens the stream with `start`, reads for `ms`, aborts, and gives the text sent. */
async function streamText(url: string, headers: Record<string, string>, start: (write: (s: object) => void) => (() => void) | void, ms = 150): Promise<string> {
  const ac = new AbortController();
  const res = stateSse(new Request(url, { headers, signal: ac.signal }), start);
  const reader = res.body!.getReader();
  const dec = new TextDecoder();
  let text = '';
  const reading = (async () => {
    for (;;) {
      const { value, done } = await reader.read().catch(() => ({ value: undefined, done: true }));
      if (done) break;
      text += dec.decode(value, { stream: true });
    }
  })();
  await sleep(ms);
  ac.abort();
  await Promise.race([reading, sleep(100)]);
  return text;
}
const frames = (t: string) => t.split('\n\n').filter((f) => f.trim() && !/^retry:/.test(f));

async function main(): Promise<void> {
  const state = toWire({ film: { slug: 'x' }, scenes: [{ id: 'S1', text: 'a'.repeat(5000) }], updatedAt: '2026-11-29T00:00:00.000Z' } as never) as object;
  const { id, json } = jsonWithId(state);
  check('the wire JSON starts with the time', json.startsWith('{"updatedAt":"2026-11-29T00:00:00.000Z",'), json.slice(0, 40));
  check('the id is made once per object', jsonWithId(state).id === id && jsonWithId(state).json === json);

  // the plain read
  const u = 'http://h/api/films/x/state';
  let r = await jsonOrUnchanged(new Request(u), state);
  check('plain read: 200 with the state and an ETag', r.status === 200 && r.headers.get('etag') === `"${id}"` && (await r.text()) === json);
  r = await jsonOrUnchanged(new Request(u, { headers: { 'if-none-match': `"${id}"` } }), state);
  check('the page holds it: 304, no body', r.status === 304 && (await r.text()) === '' && r.headers.get('etag') === `"${id}"`);
  r = await jsonOrUnchanged(new Request(u, { headers: { 'if-none-match': `W/"zzz", W/"${id}"` } }), state);
  check('a list with a weak match: 304', r.status === 304);
  r = await jsonOrUnchanged(new Request(u, { headers: { 'if-none-match': '"0123456789abcdef"' } }), state);
  check('another id: 200 with the state', r.status === 200 && (await r.text()) === json);

  // the stream
  const su = `${u}?stream=1`;
  let t = await streamText(`${su}&have=${id}`, {}, (w) => { w(state); });
  let f = frames(t);
  check('opened holding the state: one "same" frame with its id, no body', f.length === 1 && f[0] === `id: ${id}\nevent: same\ndata: ${id}`, f);
  check('…and the state text is not in it', !t.includes('aaaa'));

  t = await streamText(`${su}&have=0123456789abcdef`, {}, (w) => { w(state); });
  f = frames(t);
  check('opened holding another state: `changed` with the new id, no body', f.length === 1 && f[0] === `id: ${id}\nevent: changed\ndata: ${id}`, f.map((x) => x.slice(0, 60)));

  t = await streamText(su, {}, (w) => { w(state); });
  check('opened holding nothing: `changed`', frames(t)[0] === `id: ${id}\nevent: changed\ndata: ${id}` && !t.includes('aaaa'));

  // the same state, then only its time moves: "same", then a `stamp` of a few bytes
  const later = '2026-11-29T00:00:01.000Z';
  const restamped = toWire({ ...(state as { updatedAt: string }), updatedAt: later } as never) as object;
  t = await streamText(`${su}&have=${id}`, {}, (w) => { w(state); const tm = setTimeout(() => w(restamped), 40); return () => clearTimeout(tm); });
  f = frames(t);
  const rid = jsonWithId(restamped).id;
  check('only the time moved: a `stamp` naming the id held and the new time', f.length === 2 && /event: same/.test(f[0]) && f[1] === `id: ${rid}\nevent: stamp\ndata: ${JSON.stringify({ from: id, updatedAt: later })}`, f.map((x) => x.slice(0, 120)));
  check('…a few bytes, not the state', f[1].length < 200 && !t.includes('aaaa'), f[1].length);
  const patched = withStamp(json, later);
  check('the page\'s copy with the new time is the server\'s word for word (so its id is the new id)', patched === jsonWithId(restamped).json);

  // a change of content after "same": `changed`
  const edited = toWire({ ...(state as object), scenes: [{ id: 'S1', text: 'b' }], updatedAt: '2026-11-29T00:00:02.000Z' } as never) as object;
  t = await streamText(`${su}&have=${id}`, {}, (w) => { w(state); const tm = setTimeout(() => w(edited), 40); return () => clearTimeout(tm); });
  f = frames(t);
  check('a change of content after "same" comes as `changed`', f.length === 2 && /event: same/.test(f[0]) && f[1] === `id: ${jsonWithId(edited).id}\nevent: changed\ndata: ${jsonWithId(edited).id}`, f.map((x) => x.slice(0, 60)));

  // a change between the read and the stream: the page's id is old (its text unknown here), so `changed`, never "same"
  t = await streamText(`${su}&have=${id}`, {}, (w) => { w(restamped); });
  check('a change before the stream opened: `changed`, never "same"', frames(t).length === 1 && frames(t)[0] === `id: ${rid}\nevent: changed\ndata: ${rid}` && !t.includes('event: same'));

  t = await streamText(su, { 'last-event-id': id }, (w) => { w(state); });
  check('a reconnect holding it: nothing', frames(t).length === 0, frames(t));

  console.log(`\n${checks} checks passed`);
}
main().catch((e) => { console.error(e); process.exit(1); });
