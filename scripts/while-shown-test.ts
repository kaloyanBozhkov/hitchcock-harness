// npx tsx scripts/while-shown-test.ts
// A page that is left lets go of its live streams (src/components/data/whileShown.ts): the browser keeps the page for the
// Back button with its streams open, six connections is all it has for the app, and the next page then waits a minute.
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { whileShown } from '../src/components/data/whileShown';
import { noticePlace } from '../src/components/notify/noticePlace';

let bad = 0, n = 0;
const ok = (name: string, cond: boolean, got?: unknown): void => { n++; if (!cond) { bad++; console.error(`✗ ${name}${got === undefined ? '' : `: ${JSON.stringify(got)}`}`); } };

const page = new EventTarget();
const did: string[] = [];
const go = (name: string): string => { did.length = 0; page.dispatchEvent(new Event(name)); return did.join(','); };
const stop = whileShown((back) => { did.push(back ? 'open again' : 'open'); }, () => { did.push('close'); }, page);
ok('it opens at once', did.join() === 'open', did);
ok('the first showing of a page opens nothing twice', go('pageshow') === '', did);
ok('leaving the page closes it', go('pagehide') === 'close', did);
ok('once', go('pagehide') === '', did);
ok('the page brought back opens it again, and says so', go('pageshow') === 'open again', did);
did.length = 0; stop();
ok('stopped: closed', did.join() === 'close', did);
ok('and it hears no more', go('pageshow') === '' && go('pagehide') === '', did);

// what came while the page was left: the notices are asked for from the place it was at
{
  const p = noticePlace();
  ok('a browser that has had no notice asks for none', p.address(null) === '/api/notify', p.address(null));
  p.heard(500);   // hello: the server's number as the stream opened
  ok('…and, back on the page, for all since the stream opened', p.address(null) === '/api/notify?after=500', p.address(null));
  ok('the app started anew since the last notice: its old number does not count', p.address(40) === '/api/notify?after=500', p.address(40));
  p.heard(503);
  ok('from the last notice it had', p.address(null) === '/api/notify?after=503', p.address(null));
  ok('or that another page of this browser had: its count is read with it', p.address(510) === '/api/notify?after=510', p.address(510));
  p.heard(undefined); p.heard('9999'); p.heard(12);
  ok('nothing else moves it', p.address(null) === '/api/notify?after=503', p.address(null));
}

// every stream of the app goes through it: a new EventSource elsewhere would bring the wait back
const files = (dir: string): string[] => readdirSync(dir, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? files(join(dir, e.name)) : /\.tsx?$/.test(e.name) ? [join(dir, e.name)] : []));
const streams = files(join(__dirname, '../src')).map((f) => ({ f, text: readFileSync(f, 'utf8') })).filter((x) => x.text.includes('new EventSource('));
ok('the app has its three streams', streams.length >= 3, streams.length);
for (const { f, text } of streams) ok(`${f.split('/src/')[1]} opens its stream with whileShown`, (text.match(/new EventSource\(/g) ?? []).length === (text.match(/\bwhileShown\(/g) ?? []).length);

console.log(bad ? `${bad} of ${n} failed` : `✓ while-shown: ${n} checks`);
process.exit(bad ? 1 : 0);
