// npx tsx scripts/settings-blender-test.ts
// The Settings page's Blender row (src/server/blenderSettings.ts, in src/server/settings.ts after Higgsfield): with a
// stand-in claude, Blender and Rhubarb and a random BLENDER_PORT, it reads "missing" when Blender or the blender MCP
// server is missing, "not checked" when `claude mcp get` gives no answer, "set up · add-on not running" with nothing on
// the port and "connected" with a listener there (connected to and closed, no byte sent), with Blender's and Rhubarb's
// versions (Rhubarb missing, or needing Rosetta 2). The version, the server and Rhubarb are kept ten minutes and `fresh`
// reads them again. The claude status checks get no key; no key reaches the row or the whole Settings JSON. Then the
// route passes ?fresh=1 through. The Blender row's note says which model Blender work runs on (#90). The Blender runner row (#61): not installed, installed but not running (no heartbeat,
// or one older than a minute), running with no job yet, and running with its job now and its last job from the log
// (only its last 4 KB read; a log or heartbeat that is a link is never read).
// Everything in a temp folder, deleted after.
import { chmodSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, rmSync, symlinkSync, utimesSync, writeFileSync } from 'node:fs';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';

const root = realpathSync(mkdtempSync(path.join(os.tmpdir(), 'settings-blender-test-')));
const bin = path.join(root, 'bin');
const studio = path.join(root, 'studio');
const ENV_OUT = path.join(root, 'claude-env.txt');
const RUNS = path.join(root, 'runs.log');
const SENTINELS = { FAL_KEY: 'fal-SENTINEL-not-real-1', HARNESS_RESERVE_API_KEY: 'sk-SENTINEL-not-real-2', HARNESS_TUNNEL_TOKEN: 'tunnel-SENTINEL-not-real-3', ANTHROPIC_API_KEY: 'sk-ant-SENTINEL-not-real-4' };
for (const d of [bin, studio, path.join(root, 'harness'), path.join(root, 'rosetta')]) mkdirSync(d, { recursive: true });

let checks = 0;
function check(what: string, ok: boolean, got?: unknown): void {
  checks++;
  if (!ok) { console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got).slice(0, 900)}`}`); throw new Error(`failed: ${what}`); }
  console.log(`ok · ${what}`);
}
const script = (file: string, body: string) => { writeFileSync(file, body); chmodSync(file, 0o755); return file; };

const claude = script(path.join(bin, 'claude'), `#!/bin/sh
{ echo "cwd=$(pwd)"; env; } > "$STUB_ENV_OUT"
echo "claude $*" >> "$STUB_RUNS"
case "$1 $2" in
  "mcp get") case "\${STUB_MCP:-present}" in
      present) printf '%s:\\n  Scope: User config (available in all your projects)\\n' "$3" ;;
      missing) echo "No MCP server named \\"$3\\". Run \\\`claude mcp add\\\` to add one." >&2; exit 1 ;;
      *) exit 1 ;;
    esac ;;
  "auth status") echo '{"loggedIn": true, "authMethod": "claude.ai", "subscriptionType": "max"}' ;;
  *) echo "2.1.0 (Claude Code)" ;;
esac
`);
const blender = script(path.join(bin, 'Blender'), '#!/bin/sh\necho "Blender $*" >> "$STUB_RUNS"\n[ "$1" = --version ] && echo "Blender ${STUB_BLENDER_V:-4.5.3} LTS" && echo "\tbuild date: 2026-11-30"\n');
const rhubarb = script(path.join(bin, 'rhubarb'), '#!/bin/sh\necho "Rhubarb Lip Sync version ${STUB_RHUBARB_V:-1.14.0}"\n');
// an Intel build on Apple Silicon without Rosetta: it cannot run; setup's VERSION beside it
const intel = script(path.join(root, 'rosetta', 'rhubarb'), '#!/bin/sh\nexit 126\n');
writeFileSync(path.join(root, 'rosetta', 'VERSION'), '1.14.0 f991deacac6c973a14a4431a16a58b842f436531e120cfaea142c87c0d3ab4c5\n');

Object.assign(process.env, SENTINELS, { STUB_ENV_OUT: ENV_OUT, STUB_RUNS: RUNS, HARNESS_DIR: path.join(root, 'harness'), HARNESS_FILM_REPO: studio, HARNESS_CLAUDE_BIN: claude });
writeFileSync(path.join(root, '.env.local'), Object.entries(SENTINELS).map(([k, v]) => `${k}=${v}\n`).join(''));
const APP = process.cwd();
process.chdir(root); // .env.local is read from the working folder: this one, not the harness's

/** A free port: bound on port 0, then closed. */
function freePort(): Promise<number> {
  return new Promise((resolve) => {
    const s = net.createServer().listen(0, '127.0.0.1', () => { const p = (s.address() as net.AddressInfo).port; s.close(() => resolve(p)); });
  });
}

async function main(): Promise<void> {
  const { blenderRunnerService, blenderService } = await import('../src/server/blenderSettings');
  const { readSettings } = await import('../src/server/settings');
  const port = await freePort();
  process.env.BLENDER_PORT = String(port);
  const deps = { claudeBin: claude, studio, blender, rhubarb, needsRosetta: async () => false };
  const row = (more: Partial<typeof deps> & { fresh?: boolean } = {}) => blenderService({ ...deps, fresh: true, ...more });
  const rows: unknown[] = [];
  const kept = async (more: Parameters<typeof row>[0] = {}) => { const r = await row(more); rows.push(r); return r; };

  console.log('\n== the row');
  const NO_BLENDER = process.platform === 'darwin' ? 'Blender not found: brew install --cask blender, then ./setup.sh' : 'Blender not found: https://www.blender.org/download/, then BLENDER_BIN in .env.local and ./setup.sh';
  const none = await kept({ blender: path.join(root, 'no-blender') });
  check('Blender not found: missing, with the install line', none.state === 'missing' && none.detail === NO_BLENDER, none);
  check('…its name, how, uses and link', none.name === 'Blender' && none.how === 'Blender MCP' && none.uses === 'Blender films: building scenes and characters (the add-on), lip-sync (Rhubarb)' && none.link === 'https://github.com/ahujasid/mcp-for-blender', none);

  process.env.STUB_MCP = 'missing';
  const noMcp = await kept();
  check('the MCP server missing: missing, Blender\'s and Rhubarb\'s versions', noMcp.state === 'missing' && noMcp.detail === 'Blender 4.5.3 LTS · the blender MCP server is not set up: run ./setup.sh again · Rhubarb 1.14.0', noMcp);
  check('…looked up as blender in the studio folder, with no key in claude\'s environment', /^cwd=.*\/studio$/m.test(readFileSync(ENV_OUT, 'utf8')) && Object.values(SENTINELS).every((s) => !readFileSync(ENV_OUT, 'utf8').includes(s)));

  process.env.STUB_MCP = 'silent';
  const silent = await kept();
  check('claude mcp get gives no answer: not checked', silent.state === 'not checked' && silent.detail === `Blender 4.5.3 LTS · open Blender: the add-on starts its server on port ${port} by itself (N panel → MCP for Blender → Start if not) · Rhubarb 1.14.0`, silent);

  process.env.STUB_MCP = 'present';
  const off = await kept();
  check('set up, nothing on the port: "set up · add-on not running"', off.state === 'set up · add-on not running' && off.detail === `Blender 4.5.3 LTS · open Blender: the add-on starts its server on port ${port} by itself (N panel → MCP for Blender → Start if not) · Rhubarb 1.14.0`, off);

  let got = 0;
  let accepted = 0;
  const server = net.createServer((s) => { accepted++; s.on('data', (d) => { got += d.length; }); });
  await new Promise<void>((resolve) => server.listen(port, '127.0.0.1', resolve));
  const on = await kept();
  await new Promise((r) => setTimeout(r, 100));
  check('a listener on the port: connected', on.state === 'connected' && on.detail === `Blender 4.5.3 LTS · add-on on port ${port} · Rhubarb 1.14.0`, on);
  check('…it was connected to and sent nothing', accepted === 1 && got === 0, { accepted, got });
  await new Promise((resolve) => server.close(resolve));

  console.log('\n== Rhubarb');
  const noRh = await kept({ rhubarb: path.join(root, 'no-rhubarb') });
  check('not found: lip-sync falls back', noRh.detail?.endsWith(' · Rhubarb not found (lip-sync falls back to open/close)') ?? false, noRh);
  const rosetta = await kept({ rhubarb: intel, needsRosetta: async () => true });
  check('there, but no Rosetta 2: needs Rosetta 2, with setup\'s version', rosetta.detail?.endsWith(' · Rhubarb 1.14.0, needs Rosetta 2') ?? false, rosetta);
  const broken = await kept({ rhubarb: intel });
  check('there, Rosetta there, does not run: not found', broken.detail?.endsWith(' · Rhubarb not found (lip-sync falls back to open/close)') ?? false, broken);

  console.log('\n== kept ten minutes, fresh reads again');
  await row();
  Object.assign(process.env, { STUB_BLENDER_V: '5.0.1', STUB_RHUBARB_V: '1.15.0', STUB_MCP: 'missing' });
  const cachedRow = await row({ fresh: false });
  check('not fresh: the kept version, server and Rhubarb', cachedRow.state === 'set up · add-on not running' && (cachedRow.detail ?? '').startsWith('Blender 4.5.3 LTS · ') && (cachedRow.detail ?? '').endsWith(' · Rhubarb 1.14.0'), cachedRow);
  const freshRow = await kept({ fresh: true });
  check('fresh: read again', freshRow.state === 'missing' && freshRow.detail === 'Blender 5.0.1 LTS · the blender MCP server is not set up: run ./setup.sh again · Rhubarb 1.15.0', freshRow);
  Object.assign(process.env, { STUB_BLENDER_V: '4.5.3', STUB_RHUBARB_V: '1.14.0', STUB_MCP: 'present' });
  writeFileSync(RUNS, '');
  const [one, two] = await Promise.all([row(), row()]);
  const runs = readFileSync(RUNS, 'utf8').split('\n').filter(Boolean);
  check('two asks at once (the page and its Check): one Blender and one claude run, the same row', runs.join() === 'Blender --version,claude mcp get blender' && JSON.stringify(one) === JSON.stringify(two), runs);

  console.log('\n== the Blender runner');
  const harnessDir = path.join(root, 'runner-harness');
  const jobs = path.join(harnessDir, 'blender-jobs');
  mkdirSync(jobs, { recursive: true });
  const plist = path.join(root, 'LaunchAgents', 'com.hitchcock-harness.blender-runner.plist');
  const runner = () => blenderRunnerService({ harnessDir, plist });
  const uninstalled = await runner();
  check('no plist, no heartbeat: not installed, with the install line', uninstalled.state === 'not installed' && uninstalled.detail === 'off: scripts/blender-runner/install.sh turns it on' && uninstalled.name === 'Blender runner' && uninstalled.how === 'launchd on this Mac', uninstalled);
  mkdirSync(path.dirname(plist), { recursive: true });
  writeFileSync(plist, '<plist/>');
  const never = await runner();
  check('installed, no heartbeat: not running', never.state === 'not running' && never.detail === 'installed, but no heartbeat yet: see ~/Library/Logs/hitchcock-harness/blender-runner.out.log, or run scripts/blender-runner/install.sh again', never);
  writeFileSync(path.join(jobs, 'heartbeat'), JSON.stringify({ at: '2026-12-21T14:00:00', pid: 1, job: null }));
  const fiveMin = Date.now() / 1000 - 5 * 60;
  utimesSync(path.join(jobs, 'heartbeat'), fiveMin, fiveMin);
  const staleRow = await runner();
  check('a heartbeat 5 minutes old: not running, for 5 min', staleRow.state === 'not running' && (staleRow.detail ?? '').startsWith('installed, but no heartbeat for 5 min: '), staleRow);
  const t = Date.now() / 1000;
  utimesSync(path.join(jobs, 'heartbeat'), t, t);
  const idle = await runner();
  check('a fresh heartbeat, no job yet: running', idle.state === 'running' && idle.detail === 'no job yet', idle);
  writeFileSync(path.join(harnessDir, 'blender-runner.log'), [
    { at: '2026-12-21T13:58:00', id: 'a-1', tool: 'ffprobe', script: null, args: '', exit: 0, signal: null, seconds: 0.1 },
    { at: '2026-12-21T14:03:09', id: 'b-2', tool: 'blender', script: 'studio/tools/t/x.py', args: '', exit: 1, signal: null, seconds: 12.5 },
  ].map((l) => JSON.stringify(l)).join('\n') + '\n');
  writeFileSync(path.join(jobs, 'heartbeat'), JSON.stringify({ at: '2026-12-21T14:04:00', pid: 1, job: 'c-3' }));
  const busy = await runner();
  check('running a job: the job now, and the last job from the log', busy.state === 'running' && busy.detail === 'running job c-3 · last job b-2 (blender) · exit 1 · 2026-12-21 14:03:09', busy);
  writeFileSync(path.join(harnessDir, 'blender-runner.log'), `${JSON.stringify({ at: '2026-12-21T14:05:00', id: 'bad-x', tool: null, exit: null, signal: null, refused: 'unknown tool' })}\n`);
  writeFileSync(path.join(jobs, 'heartbeat'), JSON.stringify({ at: '2026-12-21T14:05:01', pid: 1, job: null }));
  const refused = await runner();
  check('…a refused last job says so', refused.detail === 'last job bad-x (no tool) · refused · 2026-12-21 14:05:00', refused);
  const lines = Array.from({ length: 300 }, (_, i) => JSON.stringify({ at: '2026-12-21T15:00:00', id: `j-${i}`, tool: 'ffprobe', exit: 0, signal: null, pad: 'x'.repeat(40) }));
  writeFileSync(path.join(harnessDir, 'blender-runner.log'), `${lines.join('\n')}\n`);
  const long = await runner();
  check('a log of many KB: its last line, from its last 4 KB only', long.detail === 'last job j-299 (ffprobe) · exit 0 · 2026-12-21 15:00:00', long);
  writeFileSync(path.join(root, 'secret.json'), JSON.stringify({ at: 'x', id: 'SECRET-FROM-LINK', tool: 'ffprobe', exit: 0 }));
  rmSync(path.join(harnessDir, 'blender-runner.log'));
  symlinkSync(path.join(root, 'secret.json'), path.join(harnessDir, 'blender-runner.log'));
  const linkedLog = await runner();
  check('a log that is a link: not read (no job yet)', linkedLog.detail === 'no job yet', linkedLog);
  rmSync(path.join(jobs, 'heartbeat'));
  symlinkSync(path.join(root, 'secret.json'), path.join(jobs, 'heartbeat'));
  const linkedBeat = await runner();
  check('a heartbeat that is a link: not running', linkedBeat.state === 'not running', linkedBeat);

  console.log('\n== the Settings page');
  const settings = await readSettings({ fresh: true });
  check('Services: Claude Code, Higgsfield, Blender, Blender runner, fal.ai', settings.services.map((s) => s.name).join() === 'Claude Code,Higgsfield,Blender,Blender runner,fal.ai', settings.services.map((s) => s.name));
  check('…the Higgsfield row still from claude mcp get higgsfield', settings.services[1].state === 'present', settings.services[1]);
  const NOTE = "Blender work runs on Fable (most capable), Opus if Fable is busy or not on your plan. A film's header choice overrides it, for Alma and her Blender agents.";
  check('…the Blender row says which model Blender work runs on, no other row does', settings.services[2].note === NOTE && settings.services.filter((s) => s.note).length === 1, settings.services[2]);
  const lastInit = (thread: string) => writeFileSync(path.join(root, 'harness', 'last-init.json'), JSON.stringify({ at: '2026-12-24T10:00:00Z', thread, model: 'claude-fable-5-2[1m]', mcp: [] }));
  lastInit('library');
  check('…and what it last ran on, when the last start was on Blender', (await readSettings()).services[2].note === `${NOTE} Last ran on claude-fable-5-2[1m].`);
  lastInit('settings');
  check('…not when it was any other thread', (await readSettings()).services[2].note === NOTE);
  const json = JSON.stringify({ settings, rows });
  check('no key in the Settings JSON or any row', Object.values(SENTINELS).every((s) => !json.includes(s)));
  const route = readFileSync(path.join(APP, 'src', 'app', 'api', 'settings', 'route.ts'), 'utf8');
  check('the route passes ?fresh=1 through', route.includes("const fresh = new URL(req.url).searchParams.get('fresh') === '1';") && route.includes('readSettings({ fresh })'));
}

Promise.resolve().then(main).then(() => console.log(`\n${checks} checks ok`))
  .catch((e) => { console.error(e); process.exitCode = 1; })
  .finally(() => rmSync(root, { recursive: true, force: true }));
