#!/usr/bin/env node
// npm run dev:remote [-- -p 8810]
// The app on the owner's phone with one command: `next dev` as `npm run dev` starts it, and `tailscale serve` beside it,
// open while the app runs and to this Mac's own Tailscale login only (src/proxy.ts HARNESS_TAILNET_USERS). Serve and not
// the plain Tailscale address, because a phone gives the microphone to an https page only. Never Funnel.
// .env.local is read and never written: what it sets wins. The address also goes into harness/phone-url while it works,
// for a tool in another shell (studio/tools/voices/record_page.py). It stops only what it started: a `tailscale serve` that was on before stays on.
import { spawn, spawnSync } from 'node:child_process';
import { mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import net from 'node:net';
import path from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';
import { fileURLToPath } from 'node:url';
import nextEnv from '@next/env';

const APP = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const AGAIN = 'then run npm run dev:remote again';
const HTTPS_PORTS = [443, 8443, 10000];
const START_MS = 20_000;                      // how long `tailscale serve` may take to open
const STOP_MS = 10_000;                       // how long a program may take to end before it is killed

const refuse = (why) => { console.error(`\n${why}\n`); process.exit(1); };

// The settings as the app itself reads them (.env.local, .env …). Read into a copy: the app must find its own.
const shell = { ...process.env };
const settings = { ...nextEnv.loadEnvConfig(APP, true).combinedEnv };

// ---- the app's own command, from package.json, with anything given after `--`

const words = JSON.parse(readFileSync(path.join(APP, 'package.json'), 'utf8')).scripts.dev.split(/\s+/);
const next = words.indexOf('next');
const devEnv = Object.fromEntries(words.slice(0, next).map((w) => w.split('=', 2)));
const given = process.argv.slice(2);
if (given.some((a) => /^(-H|--hostname)/.test(a))) refuse('npm run dev:remote keeps the app on this Mac, with Tailscale as the only way in, so it takes no -H. Leave it out.');
const devArgs = [...words.slice(next + 1), ...given];
/** The last -p counts, as it does for Next. */
const portAt = devArgs.findLastIndex((a) => /^(-p|--port)(=?\d+)?$/.test(a));
const port = Number(/\d+$/.exec(devArgs[portAt])?.[0] ?? devArgs[portAt + 1]);

const answers = (at) => new Promise((resolve) => {
  const s = net.connect(at, '127.0.0.1');
  s.once('connect', () => { s.destroy(); resolve(true); });
  s.once('error', () => resolve(false));
});

// ---- Tailscale (field names: ipn/ipnstate/ipnstate.go and ipn/serve.go in tailscale/tailscale)

// the App Store's Tailscale keeps its command inside the app; the variable has that one act as a command, never as the app
const tailscaleEnv = { ...shell, TAILSCALE_BE_CLI: '1' };
const programs = settings.HARNESS_TAILSCALE_BIN ? [settings.HARNESS_TAILSCALE_BIN] : ['tailscale', '/Applications/Tailscale.app/Contents/MacOS/Tailscale'];
const run = (program, args) => spawnSync(program, args, { env: tailscaleEnv, encoding: 'utf8', timeout: 15_000, stdio: ['ignore', 'pipe', 'pipe'] });

function ask(program, args) {
  const r = run(program, [...args, '--json']);
  try {
    if (r.status === 0) return JSON.parse(r.stdout) ?? {};
  } catch { /* not JSON: no answer */ }
  return refuse(`Tailscale does not answer. Open the Tailscale app, ${AGAIN}.${r.stderr ? `\n(${r.stderr.trim()})` : ''}`);
}

const NOT_RUNNING = {
  Stopped: `Tailscale is switched off on this Mac. Connect it in the Tailscale app, ${AGAIN}.`,
  NeedsMachineAuth: `This Mac waits to be approved in Tailscale's admin console (https://login.tailscale.com/admin/machines). Approve it, ${AGAIN}.`,
  Starting: `Tailscale is still starting. Wait a moment, ${AGAIN}.`,
};

/** This Mac in Tailscale: its name, and its user's login ('' for a tagged device, which has no user). */
function thisMac(program) {
  const status = ask(program, ['status']);
  if (status.BackendState !== 'Running') refuse(NOT_RUNNING[status.BackendState] ?? `Tailscale is not logged in on this Mac. Log in in the Tailscale app, ${AGAIN}.`);
  const self = status.Self ?? {};
  const host = (self.DNSName ?? '').replace(/\.$/, '');
  const https = !!status.CertDomains?.length || 'https' in (self.CapMap ?? {});
  if (!host || !https) refuse(`HTTPS is not switched on in Tailscale yet, and a phone gives the microphone to nothing else. Open https://login.tailscale.com/admin/dns, enable MagicDNS and, under "HTTPS Certificates", HTTPS, ${AGAIN}.`);
  // ids are compared as numbers: they can be longer than JSON.parse keeps exactly, and both sides lose the same digits
  const user = Object.entries(status.User ?? {}).find(([id]) => Number(id) === self.UserID)?.[1];
  return { host, login: self.Tags?.length ? '' : user?.LoginName ?? '' };
}

/** Whether a target of Tailscale's ("http://127.0.0.1:8800", "localhost:8800") is the app. */
const isApp = (target) => new RegExp(`^(\\w+(\\+insecure)?://)?(127\\.0\\.0\\.1|0\\.0\\.0\\.0|localhost|\\[::1?\\]):${port}/?$`, 'i').test(target ?? '');

/** What Tailscale has open on this Mac, port by port, in the background or in another terminal: whether its "/" is the
 *  app over https, whether it reaches the app at all, and whether Funnel shows it to the internet. */
function openPorts(program, host) {
  const config = ask(program, ['serve', 'status']);
  const all = [config, ...Object.values(config.Foreground ?? {})];
  const entries = (key) => all.flatMap((c) => Object.entries(c[key] ?? {}));
  const portOf = (hostPort) => Number(hostPort.slice(hostPort.lastIndexOf(':') + 1));
  const funnels = new Set(entries('AllowFunnel').filter(([, on]) => on).map(([hp]) => portOf(hp)));
  const tcp = entries('TCP').map(([p, h]) => [Number(p), h]);
  // a plain connection carries no word of who is asking, so the app would take it for this Mac; a service has its own
  // address in Tailscale, so its ports are not this Mac's
  const plain = [...tcp, ...Object.values(config.Services ?? {}).flatMap((s) => Object.entries(s.TCP ?? {}))].find(([, h]) => isApp(h.TCPForward));
  if (plain) refuse(`Tailscale already passes port ${plain[0]} straight on to the app, without saying who is asking, so everybody in your Tailscale network would get in. Switch that off ("${program} serve status" shows it; for this Mac's own port: "${program} serve --tcp=${plain[0]} off"), ${AGAIN}.`);
  return [...new Set([...tcp.map(([p]) => p), ...funnels])].map((p) => {
    const mine = tcp.filter(([q]) => q === p).map(([, h]) => h);
    const pages = entries('Web').filter(([hp]) => portOf(hp) === p);
    return {
      port: p,
      servesApp: mine.some((h) => h.HTTPS) && pages.some(([hp, w]) => hp === `${host}:${p}` && isApp(w.Handlers?.['/']?.Proxy)),
      reachesApp: pages.some(([, w]) => Object.values(w.Handlers ?? {}).some((h) => isApp(h.Proxy))),
      funnel: funnels.has(p),
    };
  });
}

// ---- the programs it starts, and only those are ever stopped

const started = [];
let stopping = false;
function start(command, args, options) {
  if (stopping) throw new Error('stopping');    // stop() has its list already: nothing may start after it
  const child = spawn(command, args, options);
  const one = { child, ended: undefined };
  one.end = new Promise((resolve) => {
    const over = (how) => { one.ended ??= how; resolve(one.ended); };
    child.once('exit', (code, signal) => over({ code: code ?? 1, how: signal ?? `exit ${code}` }));
    child.once('error', (e) => over({ code: 1, how: e.message }));
  });
  started.push(one);
  return one;
}

const harness = path.resolve(APP, settings.HARNESS_DIR || 'harness');
const phoneFile = path.join(harness, 'phone-url');
let written;
async function stop(code, why) {
  if (stopping) return;
  stopping = true;
  if (why) console.error(`\n${why}`);
  const running = started.filter((s) => !s.ended);
  for (const s of running) s.child.kill('SIGTERM');
  try {
    if (written && readFileSync(phoneFile, 'utf8') === written) rmSync(phoneFile);
  } catch { /* gone already */ }
  await Promise.race([Promise.all(running.map((s) => s.end)), sleep(STOP_MS)]);
  for (const s of running) if (!s.ended) s.child.kill('SIGKILL');
  process.exit(code);
}

/** Who gets in: the logins .env.local names, else this Mac's own. */
function whoGetsIn(login) {
  const named = settings.HARNESS_TAILNET_USERS?.trim();
  if (named) {
    const list = named.split(',').map((u) => u.trim()).filter(Boolean);
    return list.length ? list : refuse(`HARNESS_TAILNET_USERS in .env.local names nobody. Put your Tailscale login there or take the line out, ${AGAIN}.`);
  }
  if (!login) refuse(`This Mac is a tagged device in Tailscale, so it has no login of its own. Put yours in .env.local, as HARNESS_TAILNET_USERS=you@example.com, ${AGAIN}.`);
  if (login.includes(',')) refuse(`Your Tailscale login (${login}) has a comma in it, and the app would read it as two logins. It cannot be let in by name; use the remote-access key instead (HARNESS_TUNNEL_TOKEN, .env.example).`);
  return [login];
}

async function main() {
  if (await answers(port)) refuse(`Something already runs on port ${port}. If it is the app, stop it with Ctrl-C in its window, ${AGAIN}.`);

  const program = programs.find((p) => !run(p, ['version']).error);
  if (!program) refuse(`Tailscale is not on this Mac${settings.HARNESS_TAILSCALE_BIN ? ` at HARNESS_TAILSCALE_BIN (${settings.HARNESS_TAILSCALE_BIN})` : ''}. Install it from https://tailscale.com/download and log in, ${AGAIN}.`);
  const { host, login } = thisMac(program);
  const users = whoGetsIn(login);
  const open = openPorts(program, host);
  const shown = open.find((o) => o.funnel && o.reachesApp);
  if (shown) refuse(`Tailscale Funnel shows the app to the whole internet (port ${shown.port}). Switch it off with "${program} funnel --https=${shown.port} off", or with Ctrl-C where it runs, ${AGAIN}.`);
  const before = open.find((o) => o.servesApp);
  const at = before?.port ?? HTTPS_PORTS.find((p) => !open.some((o) => o.port === p));
  if (!at) refuse(`Tailscale already uses the ports ${HTTPS_PORTS.join(', ')} for something else. Free one ("${program} serve status" shows them), ${AGAIN}.`);

  const url = `https://${host}${at === 443 ? '' : `:${at}`}`;
  const phoneUrl = settings.HARNESS_PHONE_URL?.trim();
  const app = start(process.execPath, [path.join(APP, 'node_modules', 'next', 'dist', 'bin', 'next'), ...devArgs], {
    cwd: APP,
    stdio: 'inherit',
    env: { ...shell, ...devEnv, HARNESS_TAILNET_USERS: users.join(','), HARNESS_PHONE_URL: phoneUrl || url },
  });
  /** A program that ends by itself ends the other. The pause lets a Ctrl-C, which reaches all of them, be heard first. */
  const endsAll = (one, what) => void one.end.then(async ({ code, how }) => { await sleep(200); await stop(code || 1, `${what} (${how}).`); });
  endsAll(app, 'The app stopped');
  while (!app.ended && !(await answers(port))) await sleep(200);
  if (app.ended) return;

  if (!before) {
    // through with-parent.mjs, so that the way in closes even when this program is killed; its stdin is what tells
    const serve = start(process.execPath, [path.join(APP, 'scripts', 'with-parent.mjs'), program, 'serve', `--https=${at}`, `http://127.0.0.1:${port}`], { env: tailscaleEnv, stdio: 'pipe' });
    let said = '';
    for (const s of [serve.child.stdout, serve.child.stderr]) s.on('data', (d) => { said += d; });
    const until = Date.now() + START_MS;
    while (!serve.ended && !stopping && !said.includes(`https://${host}`) && Date.now() < until) await sleep(100);
    if (!said.includes(`https://${host}`)) return stop(1, `Tailscale did not open the way in. It said:\n${said.trim() || '(nothing)'}`);
    endsAll(serve, 'Tailscale closed the way in, so the app stops too');
  }
  if (stopping || app.ended) return;

  mkdirSync(harness, { recursive: true });
  written = `${url}\n`;                         // over what a run that was killed left; not sooner, as another may still run
  writeFileSync(phoneFile, written);
  console.log(`
The app is on your phone, for ${users.join(', ')} only. Open there, with Tailscale on:

${url}

${before ? 'Tailscale already served the app, so that stays on when the app stops.' : 'It closes with the app: Ctrl-C.'}${login && !users.includes(login) ? `
This Mac's own login, ${login}, is not in HARNESS_TAILNET_USERS (.env.local), so it does not get in. Capitals count.` : ''}${phoneUrl && phoneUrl.replace(/\/$/, '') !== url ? `
Links for the phone start with ${phoneUrl} instead (HARNESS_PHONE_URL in .env.local).` : ''}
`);
}

for (const signal of ['SIGINT', 'SIGTERM', 'SIGHUP']) process.on(signal, () => void stop(0));
/** Whatever goes wrong, nothing it started stays on. */
const failed = (e) => void stop(1, `npm run dev:remote stopped: ${e?.message ?? e}`);
process.on('uncaughtException', failed);
process.on('unhandledRejection', failed);
main().catch(failed);
