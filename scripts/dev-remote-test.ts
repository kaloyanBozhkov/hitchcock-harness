// npx tsx scripts/dev-remote-test.ts
// npm run dev:remote (scripts/dev-remote.mjs) with a stand-in `tailscale` and a stand-in `next` in a temporary copy of the
// app's folder: what it says when Tailscale is not ready, what it starts and with which settings, that Funnel stops it,
// that a way in from before stays, and that both programs end together. The real Tailscale is never asked, .env.local
// is this test's own, and only processes it started are ever stopped.
import assert from 'node:assert/strict';
import { spawn, type ChildProcess } from 'node:child_process';
import { chmodSync, copyFileSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, symlinkSync, writeFileSync } from 'node:fs';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';

const root = mkdtempSync(path.join(os.tmpdir(), 'hh-dev-remote-'));
const app = path.join(root, 'app');
const at = (...p: string[]) => path.join(root, ...p);
const HOST = 'my-mac.tail1234.ts.net';
const URL_ = `https://${HOST}`;

mkdirSync(path.join(app, 'scripts'), { recursive: true });
mkdirSync(path.join(app, 'node_modules', 'next', 'dist', 'bin'), { recursive: true });
copyFileSync('scripts/dev-remote.mjs', path.join(app, 'scripts', 'dev-remote.mjs'));
copyFileSync('package.json', path.join(app, 'package.json'));
symlinkSync(path.resolve('node_modules', '@next'), path.join(app, 'node_modules', '@next'));
// the app: says how it was started, listens on the last -p, ends on a signal
writeFileSync(path.join(app, 'node_modules', 'next', 'dist', 'bin', 'next'), `
const a = process.argv.slice(2);
require('fs').writeFileSync(${JSON.stringify(at('next.json'))}, JSON.stringify({ pid: process.pid, args: a, env: process.env }));
process.on('SIGTERM', () => process.exit(0));
require('net').createServer((s) => s.end()).listen(Number(a[a.lastIndexOf('-p') + 1]), '127.0.0.1');
`);
// tailscale: answers from two files, and stays open for \`serve\` as the real one does without --bg
const FAKE = at('tailscale');
writeFileSync(FAKE, `#!${process.execPath}
const fs = require('fs'), a = process.argv.slice(2);
fs.appendFileSync(${JSON.stringify(at('calls'))}, a.join(' ') + '\\n');
const say = (f) => { const t = fs.readFileSync(f, 'utf8'); if (t.startsWith('!')) { console.error(t.slice(1)); process.exit(1); } console.log(t); };
if (a[0] === 'version') console.log('1.106.7');
else if (a[0] === 'status') say(${JSON.stringify(at('status.json'))});
else if (a[1] === 'status') say(${JSON.stringify(at('serve.json'))});
else {
  fs.writeFileSync(${JSON.stringify(at('serve.pid'))}, String(process.pid));
  const port = a[1].split('=')[1];
  say(${JSON.stringify(at('open.txt'))});
  console.log('Available within your tailnet:\\n\\n${URL_}' + (port === '443' ? '' : ':' + port) + '/\\n|-- proxy ' + a[2] + '\\n\\nPress Ctrl+C to exit.');
  setInterval(() => {}, 1000);
}
`);
chmodSync(FAKE, 0o755);

// ids as long as Tailscale's can be: more digits than a JSON number keeps
const ID = '9007199254740993123';
type Status = { state?: string; name?: string; https?: boolean; tags?: string[] };
const status = ({ state = 'Running', name = `${HOST}.`, https = true, tags }: Status = {}) =>
  `{"BackendState":"${state}","CertDomains":${https ? `["${HOST}"]` : 'null'},"Self":{"DNSName":"${name}","UserID":${ID}${tags ? `,"Tags":${JSON.stringify(tags)}` : ''}},"User":{"12":{"LoginName":"other@example.com"},"${ID}":{"LoginName":"${tags ? 'tagged-devices' : 'me@example.com'}"}}}`;
const web = (port: number, to: string, mount = '/') => ({ TCP: { [port]: { HTTPS: true } }, Web: { [`${HOST}:${port}`]: { Handlers: { [mount]: { Proxy: to } } } } });

const freePort = () => new Promise<number>((resolve) => {
  const s = net.createServer().listen(0, '127.0.0.1', () => { const { port } = s.address() as net.AddressInfo; s.close(() => resolve(port)); });
});
const alive = (pid: number) => { try { process.kill(pid, 0); return true; } catch { return false; } };
const until = async (what: string, f: () => boolean, ms = 15_000) => {
  for (const end = Date.now() + ms; !f(); await sleep(30)) if (Date.now() > end) throw new Error(`waited too long: ${what}`);
};

const spawned: ChildProcess[] = [];
type World = { status?: string; serve?: unknown; open?: string; envLocal?: string; bin?: string; port?: number };
async function dev(w: World = {}) {
  for (const f of ['next.json', 'serve.pid', 'calls', 'app/harness']) rmSync(at(f), { recursive: true, force: true });
  const envLocal = w.envLocal ?? '# nothing set\n';
  writeFileSync(at('status.json'), w.status ?? status());
  writeFileSync(at('serve.json'), typeof w.serve === 'string' ? w.serve : JSON.stringify(w.serve ?? {}));
  writeFileSync(at('open.txt'), w.open ?? '');
  writeFileSync(path.join(app, '.env.local'), envLocal);
  const port = w.port ?? await freePort();
  const env: NodeJS.ProcessEnv = { ...process.env, HARNESS_TAILSCALE_BIN: w.bin ?? FAKE };
  for (const k of ['HARNESS_TAILNET_USERS', 'HARNESS_PHONE_URL', 'HARNESS_DIR']) delete env[k];
  const child = spawn(process.execPath, [path.join(app, 'scripts', 'dev-remote.mjs'), '-p', String(port)], { env, cwd: root });
  spawned.push(child);
  const run = { said: '', code: undefined as number | null | undefined };
  for (const s of [child.stdout, child.stderr]) s.on('data', (d) => { run.said += d; });
  child.on('close', (code) => { run.code = code; });
  const pid = (f: string) => (f === 'next' ? (JSON.parse(readFileSync(at('next.json'), 'utf8')) as { pid: number }).pid : Number(readFileSync(at('serve.pid'), 'utf8')));
  return {
    run, port, pid,
    kill: (s: NodeJS.Signals) => child.kill(s),
    up: () => until(`the address\n${run.said}`, () => /\n\nhttps:\S+\n\n/.test(run.said) || run.code !== undefined),
    over: () => until(`the end\n${run.said}`, () => run.code !== undefined),
    next: () => JSON.parse(readFileSync(at('next.json'), 'utf8')) as { pid: number; args: string[]; env: Record<string, string> },
    calls: () => readFileSync(at('calls'), 'utf8').trim().split('\n').filter((c) => !/^version|status --json$/.test(c)),
    kept: () => assert.equal(readFileSync(path.join(app, '.env.local'), 'utf8'), envLocal, '.env.local is never written'),
  };
}

const phoneFile = path.join(app, 'harness', 'phone-url');
let n = 0;
const ok = async (what: string, f: () => Promise<void>) => { await f(); n++; console.log(`ok · ${what}`); };

async function main(): Promise<void> {
  const busy = net.createServer().listen(0, '127.0.0.1');
  await new Promise((r) => busy.once('listening', r));
  const busyPort = (busy.address() as net.AddressInfo).port;
  const appOn = (p: number) => `http://127.0.0.1:${p}`;
  const p = await freePort();
  const REFUSED: [string, World, RegExp][] = [
    ['Tailscale is not installed', { bin: at('nowhere') }, /Tailscale is not on this Mac.*tailscale\.com\/download/],
    ['its app is not open', { status: '!failed to connect to local Tailscale service; is Tailscale running?' }, /does not answer\. Open the Tailscale app/],
    ['not logged in', { status: status({ state: 'NeedsLogin', name: '' }) }, /not logged in on this Mac/],
    ['switched off', { status: status({ state: 'Stopped' }) }, /switched off on this Mac/],
    ['HTTPS not switched on', { status: status({ https: false }) }, /HTTPS is not switched on.*admin\/dns/],
    ['a tagged device, no login known', { status: status({ tags: ['tag:server'] }) }, /tagged device.*HARNESS_TAILNET_USERS/],
    ['Funnel shows the app', { port: p, serve: { ...web(443, appOn(p)), AllowFunnel: { [`${HOST}:443`]: true } } }, /Funnel shows the app to the whole internet \(port 443\)/],
    ['Funnel shows it from another terminal, under a path', { port: p, serve: { Foreground: { s1: { ...web(8443, `localhost:${p}`, '/hh'), AllowFunnel: { [`${HOST}:8443`]: true } } } } }, /whole internet \(port 8443\)/],
    ['Funnel shows it as plain TCP', { port: p, serve: { TCP: { 10000: { TCPForward: `127.0.0.1:${p}` } }, AllowFunnel: { [`${HOST}:10000`]: true } } }, /whole internet \(port 10000\)/],
    ['no https port free', { serve: { TCP: { 443: { HTTPS: true }, 8443: { HTTPS: true }, 10000: { HTTPS: true } } } }, /already uses the ports 443, 8443, 10000/],
    ['the app\'s port is taken', { port: busyPort }, new RegExp(`already runs on port ${busyPort}`)],
  ];
  for (const [what, world, says] of REFUSED) {
    await ok(`${what}: one sentence, and nothing is started`, async () => {
      const d = await dev(world);
      await d.over();
      assert.equal(d.run.code, 1);
      assert.match(d.run.said, says);
      assert.match(d.run.said, /then run npm run dev:remote again/);
      assert.ok(!existsSync(at('next.json')) && !existsSync(at('serve.pid')) && !existsSync(phoneFile), d.run.said);
    });
  }
  busy.close();

  await ok('one command: the app as npm run dev starts it, for this login only, and the address on a line of its own', async () => {
    const d = await dev();
    await d.up();
    const { args, env, pid } = d.next();
    const script = (JSON.parse(readFileSync('package.json', 'utf8')) as { scripts: { dev: string } }).scripts.dev;
    assert.equal(['NEXT_TELEMETRY_DISABLED=1 next', ...args.slice(0, -2)].join(' '), script);
    assert.equal(env.NEXT_TELEMETRY_DISABLED, '1');
    assert.equal(env.HARNESS_TAILNET_USERS, 'me@example.com');
    assert.equal(env.HARNESS_PHONE_URL, URL_);
    assert.deepEqual(d.calls(), [`serve --https=443 ${appOn(d.port)}`]);
    assert.ok(d.run.said.includes(`\n${URL_}\n`) && d.run.said.includes('me@example.com only'), d.run.said);
    assert.equal(readFileSync(phoneFile, 'utf8'), `${URL_}\n`);
    const serve = d.pid('serve');
    d.kill('SIGINT');
    await d.over();
    assert.equal(d.run.code, 0);
    assert.ok(!alive(pid) && !alive(serve), 'both ended');
    assert.ok(!existsSync(phoneFile), 'the address goes with them');
    d.kept();
  });

  await ok('a way in from before is used and left on, whatever its port', async () => {
    const port = await freePort();
    const d = await dev({ port, serve: { ...web(8443, `http://localhost:${port}`), Foreground: { s1: web(443, 'http://127.0.0.1:3000') } } });
    await d.up();
    assert.ok(d.run.said.includes(`\n${URL_}:8443\n`) && d.run.said.includes('stays on'), d.run.said);
    d.kill('SIGTERM');
    await d.over();
    assert.deepEqual(d.calls().filter(Boolean), [], 'Tailscale was only asked');
  });

  await ok('443 serves something else, Funnel included: the next port', async () => {
    const d = await dev({ serve: { ...web(443, 'http://127.0.0.1:3000'), AllowFunnel: { [`${HOST}:443`]: true } } });
    await d.up();
    assert.deepEqual(d.calls(), [`serve --https=8443 ${appOn(d.port)}`]);
    assert.equal(readFileSync(phoneFile, 'utf8'), `${URL_}:8443\n`);
    d.kill('SIGINT');
    await d.over();
  });

  await ok('what .env.local sets wins, also on a tagged device', async () => {
    const d = await dev({ status: status({ tags: ['tag:server'] }), envLocal: 'HARNESS_TAILNET_USERS="you@example.com"\nHARNESS_PHONE_URL=https://phone.example.com\nHARNESS_DIR=data\n' });
    await d.up();
    assert.equal(d.next().env.HARNESS_TAILNET_USERS, 'you@example.com');
    assert.equal(d.next().env.HARNESS_PHONE_URL, 'https://phone.example.com');
    assert.ok(d.run.said.includes('you@example.com only') && d.run.said.includes('start with https://phone.example.com'), d.run.said);
    assert.equal(readFileSync(path.join(app, 'data', 'phone-url'), 'utf8'), `${URL_}\n`);
    d.kill('SIGHUP');
    await d.over();
    d.kept();
  });

  for (const [who, other, says] of [['next', 'serve', 'The app stopped'], ['serve', 'next', 'Tailscale closed the way in']] as const) {
    await ok(`${who} ends by itself: so does ${other}`, async () => {
      const d = await dev();
      await d.up();
      const rest = d.pid(other);
      process.kill(d.pid(who), 'SIGKILL');
      await d.over();
      assert.equal(d.run.code, 1);
      assert.ok(d.run.said.includes(says), d.run.said);
      assert.ok(!alive(rest) && !existsSync(phoneFile));
    });
  }

  await ok('Tailscale refuses to serve: its own words, and the app stops', async () => {
    const d = await dev({ open: '!Access denied: serve config denied' });
    await d.over();
    assert.equal(d.run.code, 1);
    assert.match(d.run.said, /did not open the way in\. It said:\nAccess denied: serve config denied/);
    assert.ok(!alive(d.next().pid));
  });

  console.log(`\n${n} checks passed`);
}

main().then(() => 0, (e: unknown) => { console.error(e); return 1; }).then(async (code) => {
  // after a failed check one may still run: it stops what it started
  for (const c of spawned) if (c.exitCode === null && c.signalCode === null) { c.kill('SIGTERM'); await new Promise((r) => c.once('exit', r)); }
  rmSync(root, { recursive: true, force: true, maxRetries: 5 });
  process.exit(code);
});
