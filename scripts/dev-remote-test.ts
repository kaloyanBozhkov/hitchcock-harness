// npx tsx scripts/dev-remote-test.ts
// npm run dev:remote (scripts/dev-remote.mjs) with a stand-in `tailscale` and a stand-in `next` in a temporary copy of the
// app's folder: what it says when Tailscale is not ready, what it starts and with which settings, that Funnel stops it,
// that a way in from before stays, and that both programs end together, however it ends. The real Tailscale is never asked, .env.local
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
const NOT_443 = [8443, 10000];                                    // what it takes by itself
/** This computer's own address on a network, in place of its Tailscale one. */
const ADDRESS = Object.values(os.networkInterfaces()).flat().find((a) => a && a.family === 'IPv4' && !a.internal)?.address ?? '127.0.0.1';

mkdirSync(path.join(app, 'scripts'), { recursive: true });
mkdirSync(path.join(app, 'node_modules', 'next', 'dist', 'bin'), { recursive: true });
for (const f of ['dev-remote.mjs', 'with-parent.mjs']) copyFileSync(path.join('scripts', f), path.join(app, 'scripts', f));
copyFileSync('package.json', path.join(app, 'package.json'));
symlinkSync(path.resolve('node_modules', '@next'), path.join(app, 'node_modules', '@next'));
// the app: says how it was started, listens on the last -p, ends on a signal
writeFileSync(path.join(app, 'node_modules', 'next', 'dist', 'bin', 'next'), `
const a = process.argv.slice(2);
require('fs').writeFileSync(${JSON.stringify(at('next.json'))}, JSON.stringify({ pid: process.pid, args: a, env: process.env }));
const slow = require('fs').existsSync(${JSON.stringify(at('slow'))}) ? 1500 : 0;   // an app that is slow to end
process.on('SIGTERM', () => setTimeout(() => process.exit(0), slow));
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
  console.log('Available within your tailnet:\\n\\n${URL_}' + ':' + port + '/\\n|-- proxy ' + a[2] + '\\n\\nPress Ctrl+C to exit.');
  setInterval(() => {}, 1000);
}
`);
chmodSync(FAKE, 0o755);

// ids as long as Tailscale's can be: more digits than a JSON number keeps
const ID = '9007199254740993123';
type Status = { state?: string; name?: string; https?: boolean; tags?: string[]; login?: string };
const LOGIN = 'me@example.com';
const status = ({ state = 'Running', name = `${HOST}.`, https = true, tags, login = LOGIN }: Status = {}) =>
  `{"BackendState":"${state}","CertDomains":${https ? `["${HOST}"]` : 'null'},"Self":{"DNSName":"${name}","TailscaleIPs":["${ADDRESS}"],"UserID":${ID}${tags ? `,"Tags":${JSON.stringify(tags)}` : ''}},"User":{"12":{"LoginName":"other@example.com"},"${ID}":{"LoginName":"${tags ? 'tagged-devices' : login}"}}}`;
const web = (port: number, to: string, mount = '/') => ({ TCP: { [port]: { HTTPS: true } }, Web: { [`${HOST}:${port}`]: { Handlers: { [mount]: { Proxy: to } } } } });

const freePort = () => new Promise<number>((resolve) => {
  const s = net.createServer().listen(0, '127.0.0.1', () => { const { port } = s.address() as net.AddressInfo; s.close(() => resolve(port)); });
});
/** A program of this computer's own on a port; undefined where the port is taken already, which is as good. */
const listen = (port: number, address: string) => new Promise<net.Server | undefined>((resolve) => {
  const s = net.createServer((c) => c.end());
  s.once('error', () => resolve(undefined));
  s.listen(port, address, () => resolve(s));
});
const answers = (port: number, address: string) => new Promise<boolean>((resolve) => {
  const s = net.connect(port, address);
  s.once('connect', () => { s.destroy(); resolve(true); });
  s.once('error', () => resolve(false));
});
const alive = (pid: number) => { try { process.kill(pid, 0); return true; } catch { return false; } };
const until = async (what: string, f: () => boolean, ms = 15_000) => {
  for (const end = Date.now() + ms; !f(); await sleep(30)) if (Date.now() > end) throw new Error(`waited too long: ${what}`);
};

const spawned: ChildProcess[] = [];
type World = { status?: string; serve?: unknown; open?: string; envLocal?: string; bin?: string; port?: number; args?: string[]; slow?: boolean; keep?: boolean };
async function dev(world: World = {}) {
  // a port of its own for the phone, unless the case is about which one is taken
  const w = { ...world, args: world.args ?? ['--phone-port', String(await freePort())] };
  for (const f of ['next.json', 'serve.pid', 'calls', ...(w.keep ? [] : ['app/harness'])]) rmSync(at(f), { recursive: true, force: true });
  rmSync(at('slow'), { force: true });
  if (w.slow) writeFileSync(at('slow'), '');
  const envLocal = w.envLocal ?? '# nothing set\n';
  writeFileSync(at('status.json'), w.status ?? status());
  writeFileSync(at('serve.json'), typeof w.serve === 'string' ? w.serve : JSON.stringify(w.serve ?? {}));
  writeFileSync(at('open.txt'), w.open ?? '');
  writeFileSync(path.join(app, '.env.local'), envLocal);
  const port = w.port ?? await freePort();
  const env: NodeJS.ProcessEnv = { ...process.env, HARNESS_TAILSCALE_BIN: w.bin ?? FAKE };
  for (const k of ['HARNESS_TAILNET_USERS', 'HARNESS_PHONE_URL', 'HARNESS_DIR']) delete env[k];
  const child = spawn(process.execPath, [path.join(app, 'scripts', 'dev-remote.mjs'), '-p', String(port), ...w.args], { env, cwd: root });
  spawned.push(child);
  const run = { said: '', code: undefined as number | null | undefined };
  for (const s of [child.stdout, child.stderr]) s.on('data', (d) => { run.said += d; });
  child.on('close', (code) => { run.code = code; });
  const pid = (f: string) => (f === 'next' ? (JSON.parse(readFileSync(at('next.json'), 'utf8')) as { pid: number }).pid : Number(readFileSync(at('serve.pid'), 'utf8')));
  return {
    run, port, pid, phone: w.args[1],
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
    ['HTTPS not switched on', { status: status({ https: false }) }, /HTTPS is not switched on.*admin\/dns.*MagicDNS changes how names are looked up on all your devices.*something\.internal/],
    ['a tagged device, no login known', { status: status({ tags: ['tag:server'] }) }, /tagged device.*HARNESS_TAILNET_USERS/],
    ['Funnel shows the app', { port: p, serve: { ...web(443, appOn(p)), AllowFunnel: { [`${HOST}:443`]: true } } }, /Funnel shows the app to the whole internet \(port 443\)/],
    ['Funnel shows it from another terminal, under a path', { port: p, serve: { Foreground: { s1: { ...web(8443, `localhost:${p}`, '/hh'), AllowFunnel: { [`${HOST}:8443`]: true } } } } }, /whole internet \(port 8443\)/],
    ['a plain TCP way in from before, open to the whole tailnet', { port: p, serve: { TCP: { 9000: { TCPForward: `localhost:${p}` } } } }, /passes port 9000 straight on to the app.*everybody in your Tailscale network/],
    ['the same in a service of Tailscale\'s', { port: p, serve: { Services: { 'svc:x': { TCP: { 9001: { TCPForward: `127.0.0.1:${p}`, TerminateTLS: HOST } } } } } }, /passes port 9001 straight on/],
    ['a login with a comma', { status: status({ login: 'me,other@example.com' }) }, /has a comma in it.*HARNESS_TUNNEL_TOKEN/],
    ['a list of logins with nobody in it', { envLocal: 'HARNESS_TAILNET_USERS=", ,"\n' }, /names nobody/],
    ['another address to listen on', { args: ['-H', '0.0.0.0'] }, /takes no -H/],
    ['no port free for the phone', { args: [], serve: { TCP: { 8443: { HTTPS: true }, 10000: { HTTPS: true } } } }, /The ports 8443 and 10000 are in use.*--phone-port/],
    ['443 asked for', { args: ['--phone-port', '443'] }, /Port 443 is never used/],
    ['no port after --phone-port', { args: ['--phone-port'] }, /takes a port from 1024/],
    ['the app\'s port is taken', { port: busyPort }, new RegExp(`already runs on port ${busyPort}`)],
  ];
  for (const [what, world, says] of REFUSED) {
    await ok(`${what}: one sentence, and nothing is started`, async () => {
      const d = await dev(world);
      await d.over();
      assert.equal(d.run.code, 1);
      assert.match(d.run.said, says);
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
    const url = `${URL_}:${d.phone}`;
    assert.equal(env.HARNESS_PHONE_URL, url);
    assert.deepEqual(d.calls(), [`serve --https=${d.phone} ${appOn(d.port)}`]);
    assert.ok(d.run.said.includes(`\n${url}\n`) && d.run.said.includes('me@example.com only'), d.run.said);
    assert.equal(readFileSync(phoneFile, 'utf8'), `${URL_}:${d.phone}\n`);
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
    const d = await dev({ port, args: [], serve: { ...web(8443, `http://localhost:${port}`), Foreground: { s1: web(443, 'http://127.0.0.1:3000') } } });
    await d.up();
    assert.ok(d.run.said.includes(`\n${URL_}:8443\n`) && d.run.said.includes('stays on'), d.run.said);
    d.kill('SIGTERM');
    await d.over();
    assert.deepEqual(d.calls().filter(Boolean), [], 'Tailscale was only asked');
  });

  await ok('never 443, also when nothing is there and when it serves the app from before', async () => {
    const port = await freePort();
    for (const serve of [{}, web(443, `http://127.0.0.1:${port}`), { ...web(443, 'http://127.0.0.1:3000'), AllowFunnel: { [`${HOST}:443`]: true } }]) {
      const d = await dev({ port, args: [], serve });
      await d.up();
      const [call] = d.calls();
      assert.ok(NOT_443.some((p) => call === `serve --https=${p} ${appOn(port)}`), call);
      assert.equal(d.run.said.includes('serve --https=443 off'), JSON.stringify(serve).includes(String(port)), d.run.said);
      d.kill('SIGINT');
      await d.over();
    }
  });

  await ok('a program of the owner\'s own on the port, at any of the Mac\'s addresses: the next port, and the program is left alone', async () => {
    for (const address of new Set(['127.0.0.1', '::1', ADDRESS])) {
      const own = await listen(8443, address);
      if (!await answers(8443, address)) continue;                  // no IPv6 here, say
      const d = await dev({ args: [] });
      await d.up();
      if (await answers(10000, '127.0.0.1')) assert.match(d.run.said, /are in use on this Mac/);
      else assert.deepEqual(d.calls(), [`serve --https=10000 ${appOn(d.port)}`], address);
      assert.ok(await answers(8443, address));
      d.kill('SIGINT');
      await d.over();
      const named = await dev({ args: ['--phone-port=8443'] });       // the one asked for, and no other in its place
      await named.over();
      assert.match(named.run.said, /Port 8443 is in use on this Mac/);
      await new Promise((r) => (own ? own.close(r) : r(undefined)));
    }
  });

  await ok('what .env.local sets wins, also on a tagged device', async () => {
    const d = await dev({ status: status({ tags: ['tag:server'] }), envLocal: 'HARNESS_TAILNET_USERS="you@example.com"\nHARNESS_PHONE_URL=https://phone.example.com\nHARNESS_DIR=data\n' });
    await d.up();
    assert.equal(d.next().env.HARNESS_TAILNET_USERS, 'you@example.com');
    assert.equal(d.next().env.HARNESS_PHONE_URL, 'https://phone.example.com');
    assert.ok(d.run.said.includes('you@example.com only') && d.run.said.includes('start with https://phone.example.com'), d.run.said);
    assert.equal(readFileSync(path.join(app, 'data', 'phone-url'), 'utf8'), `${URL_}:${d.phone}\n`);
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

  await ok('the address cannot be written: nothing stays on', async () => {
    mkdirSync(at('locked'), { mode: 0o500 });
    const d = await dev({ envLocal: `HARNESS_DIR=${at('locked')}\n` });
    await d.over();
    assert.equal(d.run.code, 1);
    assert.match(d.run.said, /dev:remote stopped: EACCES/);
    assert.ok(!alive(d.pid('serve')) && !alive(d.next().pid));
  });

  await ok('Ctrl-C while it starts, the app slow to end: Tailscale is never opened', async () => {
    const d = await dev({ slow: true });
    await until('the app', () => existsSync(at('next.json')));
    d.kill('SIGINT');
    await d.over();
    await sleep(300);
    assert.equal(d.run.code, 0);
    assert.ok(!existsSync(at('serve.pid')) && !alive(d.next().pid), d.run.said);
  });

  await ok('killed with -9: the way in closes; the next start writes over the address left behind, a refused one leaves it', async () => {
    const d = await dev();
    await d.up();
    const serve = d.pid('serve');
    d.kill('SIGKILL');
    await until('the way in to close', () => !alive(serve));
    process.kill(d.next().pid, 'SIGKILL');   // the app itself stays, on this Mac only
    writeFileSync(phoneFile, 'https://another.example\n');   // as a run on another port may have it
    const refused = await dev({ status: status({ state: 'Stopped' }), keep: true });
    await refused.over();
    assert.equal(readFileSync(phoneFile, 'utf8'), 'https://another.example\n', 'it could not start, so it changes nothing');
    const again = await dev({ keep: true });
    await again.up();
    assert.equal(readFileSync(phoneFile, 'utf8'), `${URL_}:${again.phone}\n`);
    again.kill('SIGINT');
    await again.over();
    assert.ok(!existsSync(phoneFile));
  });

  await ok('this Mac\'s login in other capitals in .env.local: it says so', async () => {
    const d = await dev({ envLocal: 'HARNESS_TAILNET_USERS=Me@Example.com\n' });
    await d.up();
    assert.match(d.run.said, /own login, me@example\.com, is not in HARNESS_TAILNET_USERS/);
    d.kill('SIGINT');
    await d.over();
  });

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
