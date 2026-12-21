// npx tsx scripts/setup-blender-test.ts
// ./setup.sh's Blender step (scripts/blender-setup.sh, scripts/blender/enable-addon.py), run for real on stand-ins: a temp
// HOME and a PATH of stubs that write each call to calls.log (claude, uvx, curl, ditto, unzip, shasum, uname, arch,
// softwareupdate), a stand-in Blender that runs the add-on script with python3 and a fake bpy (its add-ons folder and
// saved preferences in the temp folder), and fixtures for the add-on and the Rhubarb zip. The script is copied with only its
// two sha256 lines set to the fixtures' (after checking the real pins). A fresh run sets everything up; a run again changes
// nothing; a changed download is refused (by the script and by enable-addon.py); another add-on version, one installed
// another way (addon.py, an extension) and a server set up by hand are left; this app's earlier unpinned server is
// replaced once; a Blender just upgraded is left until opened once; a hung Blender or `claude mcp get` meets the time
// limit; RHUBARB_BIN is read from .env.local too; no Rosetta gives its line, never runs it; on Linux no Rhubarb
// download; no key reaches the output; the how-to-start line only when the add-on is ready. Then setup.sh (its
// BLENDER_BIN from .env.local, run) and mac-setup.sh, read. Never a real Blender, Claude config or network; the temp
// folder is deleted after.
import { spawnSync } from 'node:child_process';
import { chmodSync, copyFileSync, existsSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, rmSync, statSync, utimesSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import os from 'node:os';
import path from 'node:path';

const PINS = {
  SERVER_PKG: 'mcp-for-blender@2.6.7',
  ADDON_COMMIT: '4cae3ff6fd797c89a04a954a27f837d7dbcebc78',
  ADDON_SHA256: 'd3af9b040e480123739e98208411fe4e1f172a8b567f409fbb3b017f002616ad',
  RHUBARB_VERSION: '1.14.0',
  RHUBARB_URL: 'https://github.com/DanielSWolf/rhubarb-lip-sync/releases/download/v1.14.0/Rhubarb-Lip-Sync-1.14.0-macOS.zip',
  RHUBARB_SHA256: 'f991deacac6c973a14a4431a16a58b842f436531e120cfaea142c87c0d3ab4c5',
};
const SENTINELS = { FAL_KEY: 'fal-SENTINEL-not-real-1', HARNESS_RESERVE_API_KEY: 'sk-SENTINEL-not-real-2', HARNESS_TUNNEL_TOKEN: 'tunnel-SENTINEL-not-real-3' };

const root = realpathSync(mkdtempSync(path.join(os.tmpdir(), 'setup-blender-test-')));
const app = path.join(root, 'app');
const bin = path.join(root, 'bin');
const fix = path.join(root, 'fix');
const fakeBpy = path.join(root, 'fakebpy');
const CALLS = path.join(root, 'calls.log');
const BLENDER = path.join(root, 'Blender.app', 'Contents', 'MacOS', 'Blender');
for (const d of [path.join(app, 'scripts', 'blender'), path.join(app, 'studio'), bin, fix, path.join(fakeBpy, 'bpy'), path.dirname(BLENDER)]) mkdirSync(d, { recursive: true });

let checks = 0;
function check(what: string, ok: boolean, got?: unknown): void {
  checks++;
  if (!ok) { console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got).slice(0, 1500)}`}`); throw new Error(`failed: ${what}`); }
  console.log(`ok · ${what}`);
}
const sha256 = (file: string) => createHash('sha256').update(readFileSync(file)).digest('hex');
const script = (file: string, body: string) => { writeFileSync(file, body); chmodSync(file, 0o755); };
const python = spawnSync('python3', ['-c', 'import sys; print(sys.executable)'], { encoding: 'utf8' }).stdout.trim();

// ---- the stubs: each writes "<name> <args>" to calls.log
const log = 'printf \'%s\\n\' "$(basename "$0") $*" >> "$CALLS"';
script(path.join(bin, 'uname'), `#!/bin/sh\ncase "$1" in -m) echo "\${STUB_ARCH:-arm64}" ;; *) echo "\${STUB_OS:-Darwin}" ;; esac\n`);
script(path.join(bin, 'arch'), `#!/bin/sh\n${log}\n[ "\${STUB_ROSETTA:-1}" = 1 ]\n`);
script(path.join(bin, 'softwareupdate'), `#!/bin/sh\n${log}\n`);
script(path.join(bin, 'uvx'), `#!/bin/sh\n${log}\n`);
script(path.join(bin, 'claude'), `#!/bin/sh
case "$1 $2" in
  "mcp get") printf '%s\\n' "claude $* (in $PWD)" >> "$CALLS"
    [ "$STUB_MCP" = missing ] && { echo "No MCP server named \"$3\". Run \\\`claude mcp add\\\` to add one." >&2; exit 1; }
    [ "$STUB_MCP" = hang ] && exec sleep 30
    cat "$FIX/mcp-$STUB_MCP.txt" ;;
  *) ${log} ;;
esac
`);
script(path.join(bin, 'curl'), `#!/bin/sh
${log}
out=""; url=""
while [ $# -gt 0 ]; do case "$1" in -o) out="$2"; shift 2 ;; -*) shift ;; *) url="$1"; shift ;; esac; done
case "$url" in
  "https://raw.githubusercontent.com/ahujasid/mcp-for-blender/${PINS.ADDON_COMMIT}/addon.py") cp "$FIX/\${STUB_ADDON:-addon.py}" "$out" ;;
  "${PINS.RHUBARB_URL}") cp "$FIX/\${STUB_RHUBARB:-rhubarb.zip}" "$out" ;;
  *) exit 22 ;;
esac
`);
// the zip shim keeps the files' modes, as ditto and unzip do
const unzipPy = 'import os, sys, zipfile\nz = zipfile.ZipFile(sys.argv[1])\nfor i in z.infolist():\n    p = z.extract(i, sys.argv[2])\n    m = i.external_attr >> 16\n    if m: os.chmod(p, m & 0o777)\n';
writeFileSync(path.join(fix, 'unzip.py'), unzipPy);
script(path.join(bin, 'ditto'), `#!/bin/sh\n${log}\nexec python3 "$FIX/unzip.py" "$3" "$4"\n`);
script(path.join(bin, 'unzip'), `#!/bin/sh\n${log}\nexec python3 "$FIX/unzip.py" "$2" "$4"\n`);
script(path.join(bin, 'shasum'), '#!/bin/sh\nexec python3 -c \'import hashlib, sys; print(hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest() + "  " + sys.argv[1])\' "$3"\n');
spawnSync('ln', ['-s', python, path.join(bin, 'python3')]);
// Blender: --version, or the -P script run with python3 and the fake bpy; STUB_HANG never ends
script(BLENDER, `#!/bin/sh
printf '%s\\n' "Blender $*" >> "$CALLS"
[ "$1" = --version ] && { echo "Blender 4.5.3 LTS"; exit 0; }
[ -n "\${STUB_HANG:-}" ] && exec sleep 30
while [ $# -gt 0 ] && [ "$1" != -P ]; do shift; done
file="$2"; shift 2
PYTHONPATH="$FAKE_BPY" exec python3 "$file" "$@"
`);
// the fake bpy: the user add-ons folder, the enabled add-ons and their preferences, saved in a JSON file on save_userpref
writeFileSync(path.join(fakeBpy, 'bpy', '__init__.py'), `import json, os
from types import SimpleNamespace
STATE = os.environ['FAKE_BPY_STATE']
DEFAULTS = {'bind_address': 'localhost', 'allow_remote_connections': False, 'telemetry_consent': False}
def _log(s):
    with open(os.environ['CALLS'], 'a') as f:
        f.write('bpy ' + s + '\\n')
try:
    _saved = json.load(open(STATE))
except FileNotFoundError:
    _saved = {}
_addons = {m: SimpleNamespace(preferences=SimpleNamespace(**{**DEFAULTS, **p})) for m, p in _saved.items()}
USER = os.environ['FAKE_BPY_USER']
def _user_resource(kind, path='', create=False):
    d = os.path.join(USER, {'SCRIPTS': 'scripts', 'CONFIG': 'config', 'EXTENSIONS': 'extensions'}[kind], path)
    if create:
        os.makedirs(d, exist_ok=True)
    return d
def _addon_enable(module):
    _log('addon_enable ' + module)
    if os.path.exists(os.path.join(USER, 'scripts', 'addons', module + '.py')):
        _addons[module] = SimpleNamespace(preferences=SimpleNamespace(**DEFAULTS))
    return {'FINISHED'}
def _save_userpref():
    _log('save_userpref')
    json.dump({m: vars(a.preferences) for m, a in _addons.items()}, open(STATE, 'w'))
    os.makedirs(os.path.join(USER, 'config'), exist_ok=True)
    open(os.path.join(USER, 'config', 'userpref.blend'), 'w').close()
utils = SimpleNamespace(user_resource=_user_resource)
context = SimpleNamespace(preferences=SimpleNamespace(addons=_addons))
_copy_prev = SimpleNamespace(poll=lambda: os.environ.get('FAKE_BPY_PREV') == '1')
ops = SimpleNamespace(preferences=SimpleNamespace(addon_enable=_addon_enable, copy_prev=_copy_prev), wm=SimpleNamespace(save_userpref=_save_userpref))
`);

// ---- the fixtures: an add-on, a changed one, the Rhubarb release zip and a changed one, and what `claude mcp get` prints
writeFileSync(path.join(fix, 'addon.py'), 'bl_info = {"name": "MCP for Blender"}  # the test\'s stand-in\n');
writeFileSync(path.join(fix, 'addon-changed.py'), 'bl_info = {"name": "MCP for Blender"}  # changed on the way\n');
const zipPy = `import sys, zipfile
def add(z, name, text, mode):
    i = zipfile.ZipInfo(name); i.external_attr = mode << 16; z.writestr(i, text)
with zipfile.ZipFile(sys.argv[1], 'w') as z:
    add(z, 'Rhubarb-Lip-Sync-1.14.0-macOS/rhubarb', '#!/bin/sh\\necho "Rhubarb Lip Sync version 1.14.0"\\n', 0o100755)
    add(z, 'Rhubarb-Lip-Sync-1.14.0-macOS/res/sphinx/acoustic-model/mdef', 'x', 0o100644)
    if len(sys.argv) > 2: add(z, 'extra', 'changed', 0o100644)
`;
spawnSync(python, ['-c', zipPy, path.join(fix, 'rhubarb.zip')]);
spawnSync(python, ['-c', zipPy, path.join(fix, 'rhubarb-changed.zip'), 'changed']);
const mcpGet = (scope: string, command: string, args: string, env: string[]) =>
  `blender:\n  Scope: ${scope}\n  Status: ✓ Connected\n  Type: stdio\n  Command: ${command}\n  Args: ${args}\n  Environment:\n${env.map((e) => `    ${e}\n`).join('')}\nTo remove this server, run: claude mcp remove "blender" -s user\n`;
const USER = 'User config (available in all your projects)';
writeFileSync(path.join(fix, 'mcp-pinned.txt'), mcpGet(USER, path.join(bin, 'uvx'), PINS.SERVER_PKG, ['DISABLE_TELEMETRY=true']));
writeFileSync(path.join(fix, 'mcp-ours.txt'), mcpGet(USER, '/opt/homebrew/bin/uvx', 'mcp-for-blender', ['DISABLE_TELEMETRY=true']));
writeFileSync(path.join(fix, 'mcp-oldname.txt'), mcpGet(USER, '/opt/homebrew/bin/uvx', 'blender-mcp', []));
writeFileSync(path.join(fix, 'mcp-custom.txt'), mcpGet('Local config (private to you in this project)', '/usr/local/bin/node', '/Users/k/blender-server.js', ['BLENDER_HOST=localhost']));
writeFileSync(path.join(fix, 'mcp-pinned-telemetry.txt'), mcpGet(USER, path.join(bin, 'uvx'), PINS.SERVER_PKG, []));

// ---- the script, with only its two sha256 lines set to the fixtures'
const REAL = readFileSync(path.resolve('scripts', 'blender-setup.sh'), 'utf8');
console.log('\n== the pins');
for (const [k, v] of Object.entries(PINS)) check(`blender-setup.sh pins ${k}=${v.length > 40 ? `${v.slice(0, 12)}…` : v}`, REAL.split('\n').includes(`${k}=${v}`));
const ADDON_SHA = sha256(path.join(fix, 'addon.py'));
const RH_SHA = sha256(path.join(fix, 'rhubarb.zip'));
const copy = REAL.replace(`ADDON_SHA256=${PINS.ADDON_SHA256}`, `ADDON_SHA256=${ADDON_SHA}`).replace(`RHUBARB_SHA256=${PINS.RHUBARB_SHA256}`, `RHUBARB_SHA256=${RH_SHA}`);
check('…the copy differs from it in those two lines only', copy.split('\n').filter((l, i) => l !== REAL.split('\n')[i]).length === 2);
script(path.join(app, 'scripts', 'blender-setup.sh'), copy);
copyFileSync(path.resolve('scripts', 'blender', 'enable-addon.py'), path.join(app, 'scripts', 'blender', 'enable-addon.py'));
writeFileSync(path.join(app, '.env.local'), Object.entries(SENTINELS).map(([k, v]) => `${k}=${v}\n`).join(''));

// ---- one Mac per case: its HOME, Blender's add-ons folder and saved preferences
interface Mac { home: string; user: string; addons: string; state: string; rhubarb: string }
let macs = 0;
function mac(): Mac {
  const d = path.join(root, `mac${++macs}`);
  const user = path.join(d, 'blender', '4.5');
  const m = { home: path.join(d, 'home'), user, addons: path.join(user, 'scripts', 'addons'), state: path.join(d, 'userpref.json'), rhubarb: '' };
  m.rhubarb = path.join(m.home, 'Library', 'Application Support', 'hitchcock-harness', 'rhubarb');
  mkdirSync(m.home, { recursive: true });
  return m;
}
type Run = { code: number | null; out: string; calls: string[]; secs: number };
const outputs: string[] = [];
function run(m: Mac, env: Record<string, string> = {}, args = [BLENDER]): Run {
  writeFileSync(CALLS, '');
  const t0 = Date.now();
  const r = spawnSync('/bin/bash', [path.join(app, 'scripts', 'blender-setup.sh'), ...args], {
    cwd: root, encoding: 'utf8', timeout: 60_000,
    // only these variables: no real HOME, PATH or key reaches the script
    env: { PATH: `${bin}:/usr/bin:/bin`, HOME: m.home, TMPDIR: root, CALLS, FIX: fix, FAKE_BPY: fakeBpy, FAKE_BPY_USER: m.user, FAKE_BPY_STATE: m.state, PYTHONDONTWRITEBYTECODE: '1', HH_BLENDER_TIMEOUT_S: '20', STUB_MCP: 'missing', ...SENTINELS, ...env } as unknown as NodeJS.ProcessEnv,
  });
  const out = `${r.stdout}${r.stderr}`;
  outputs.push(out, readFileSync(CALLS, 'utf8'));
  return { code: r.status, out, calls: readFileSync(CALLS, 'utf8').split('\n').filter(Boolean), secs: (Date.now() - t0) / 1000 };
}
const has = (r: Run, line: string) => r.out.split('\n').includes(line);
const called = (r: Run, start: string) => r.calls.filter((c) => c.startsWith(start));
const saved = (m: Mac) => JSON.parse(readFileSync(m.state, 'utf8')) as Record<string, Record<string, unknown>>;
const SAFE = { bind_address: 'localhost', allow_remote_connections: false, telemetry_consent: false };
const CHANGES = ['claude mcp add-json', 'claude mcp remove', 'curl', 'bpy addon_enable', 'bpy save_userpref'];
const OK_ADDON = '  ok    the MCP for Blender add-on is installed and enabled';
const TODO_ADDON = '  todo  in Blender, Preferences → Add-ons → enable "MCP for Blender"';
const DONE = 'Blender: open it, press N in the 3D view, "MCP for Blender" tab: the server starts by itself (Start MCP Server if not).';

function main(): void {
  console.log('\n== no Blender program given');
  const none = run(mac(), {}, []);
  check('stops with its usage, nothing called', none.code !== 0 && /usage: scripts\/blender-setup\.sh <the Blender program>/.test(none.out) && none.calls.length === 0, none);

  console.log('\n== a fresh run');
  const a = mac();
  const fresh = run(a);
  check('exits 0', fresh.code === 0, fresh.out);
  check('looks the server up from the studio folder', called(fresh, 'claude mcp get blender').join() === `claude mcp get blender (in ${path.join(app, 'studio')})`, fresh.calls);
  const add = called(fresh, 'claude mcp add-json -s user blender ');
  const json = add.length === 1 ? JSON.parse(add[0].slice('claude mcp add-json -s user blender '.length)) : undefined;
  check('adds blender at user scope: the absolute uvx, the pinned package, telemetry off', JSON.stringify(json) === JSON.stringify({ type: 'stdio', command: path.join(bin, 'uvx'), args: [PINS.SERVER_PKG], env: { DISABLE_TELEMETRY: 'true' } }), add);
  check('…and says so', has(fresh, '  ok    added the blender MCP server (mcp-for-blender@2.6.7, telemetry off)'), fresh.out);
  check('downloads the server\'s package ahead', called(fresh, 'uvx').join() === `uvx ${PINS.SERVER_PKG} --help`, fresh.calls);
  check('downloads the add-on at the pinned commit', called(fresh, 'curl').some((c) => c.endsWith(`https://raw.githubusercontent.com/ahujasid/mcp-for-blender/${PINS.ADDON_COMMIT}/addon.py`)), fresh.calls);
  const runs = called(fresh, `Blender -b`);
  check('runs Blender headless twice (look, then install), never with --factory-startup', runs.length === 2 && runs.every((c) => c.startsWith(`Blender -b --python-exit-code 1 -noaudio -P ${path.join(app, 'scripts', 'blender', 'enable-addon.py')} -- `)) && !fresh.calls.some((c) => c.includes('factory')), runs);
  check('installs blender_mcp.py into Blender\'s user add-ons folder', readFileSync(path.join(a.addons, 'blender_mcp.py'), 'utf8') === readFileSync(path.join(fix, 'addon.py'), 'utf8'));
  check('enables it and saves the preferences once, with the three safe settings', called(fresh, 'bpy').join() === 'bpy addon_enable blender_mcp,bpy save_userpref' && JSON.stringify(saved(a).blender_mcp) === JSON.stringify(SAFE), { calls: fresh.calls, saved: existsSync(a.state) && saved(a) });
  check('…and says so', has(fresh, OK_ADDON), fresh.out);
  check('installs Rhubarb 1.14.0 with its res/ and VERSION', existsSync(path.join(a.rhubarb, 'rhubarb')) && existsSync(path.join(a.rhubarb, 'res', 'sphinx', 'acoustic-model', 'mdef')) && readFileSync(path.join(a.rhubarb, 'VERSION'), 'utf8') === `1.14.0 ${RH_SHA}\n`);
  check('…says the download\'s size first, and the version under Rosetta 2 after', has(fresh, '  downloading Rhubarb 1.14.0 (about 87 MB, once) …') && has(fresh, '  ok    Rhubarb 1.14.0 (Rosetta 2)'), fresh.out);
  check('…extracted with ditto, beside its place, nothing left over', called(fresh, 'ditto').length === 1 && !spawnSync('ls', ['-a', path.dirname(a.rhubarb)], { encoding: 'utf8' }).stdout.includes('.new.'));
  check('no warn or todo line; the last line says how to start the add-on', !/^ {2}(warn|todo) /m.test(fresh.out) && fresh.out.trim().endsWith(DONE), fresh.out);
  check('…its MCP server lookup got the real "not set up" line of Claude Code 2.1', called(fresh, 'claude mcp add-json').length === 1);

  console.log('\n== a run again');
  const old = new Date('2026-01-01T00:00:00Z');
  utimesSync(path.join(a.addons, 'blender_mcp.py'), old, old);
  const again = run(a, { STUB_MCP: 'pinned' });
  check('exits 0, changes nothing (no add-json, remove, download, enable or save)', again.code === 0 && !again.calls.some((c) => CHANGES.some((x) => c.startsWith(x))), again.calls);
  check('…Blender runs once, the add-on file is not copied again', called(again, 'Blender -b').length === 1 && statSync(path.join(a.addons, 'blender_mcp.py')).mtimeMs === old.getTime());
  check('…the how-to-start line again', again.out.trim().endsWith(DONE), again.out);
  check('…each part says it is left as it is', ['  ok    the blender MCP server is set up (left as it is)', `${OK_ADDON} (left as it is)`, '  ok    Rhubarb 1.14.0 (Rosetta 2) (left as it is)'].every((l) => has(again, l)), again.out);
  const prefs = saved(a);
  prefs.blender_mcp.telemetry_consent = true;
  prefs.blender_mcp.bind_address = '0.0.0.0';
  writeFileSync(a.state, JSON.stringify(prefs));
  const drift = run(a, { STUB_MCP: 'pinned' });
  check('a safe setting changed in Blender: written back and saved once, nothing else', called(drift, 'bpy').join() === 'bpy save_userpref' && JSON.stringify(saved(a).blender_mcp) === JSON.stringify(SAFE) && has(drift, OK_ADDON), { calls: drift.calls, saved: saved(a) });
  const rhBin = run(mac(), { STUB_MCP: 'pinned', RHUBARB_BIN: path.join(a.rhubarb, 'rhubarb') });
  const envLocal = (extra: string) => writeFileSync(path.join(app, '.env.local'), `${Object.entries(SENTINELS).map(([k, v]) => `${k}=${v}\n`).join('')}${extra}`);
  envLocal(`RHUBARB_BIN="${path.join(a.rhubarb, 'rhubarb')}"\n`);
  const rhLocal = run(mac(), { STUB_MCP: 'pinned' });
  check('RHUBARB_BIN in .env.local: no Rhubarb download', !called(rhLocal, 'curl').some((c) => c.includes('rhubarb')) && has(rhLocal, '  ok    Rhubarb 1.14.0 (Rosetta 2) (left as it is)'), rhLocal);
  const tilde = mac();
  mkdirSync(path.join(tilde.home, 'rh'), { recursive: true });
  copyFileSync(path.join(a.rhubarb, 'rhubarb'), path.join(tilde.home, 'rh', 'rhubarb'));
  chmodSync(path.join(tilde.home, 'rh', 'rhubarb'), 0o755);
  envLocal('RHUBARB_BIN=/not/this\nexport RHUBARB_BIN=~/rh/rhubarb   # my own build\n');
  const rhTilde = run(tilde, { STUB_MCP: 'pinned' });
  envLocal('');
  check('…its last line, with ~/ for the HOME and a trailing # comment', !called(rhTilde, 'curl').some((c) => c.includes('rhubarb')) && has(rhTilde, '  ok    Rhubarb 1.14.0 (Rosetta 2) (left as it is)') && !existsSync(tilde.rhubarb), rhTilde);
  check('RHUBARB_BIN set: no Rhubarb download', !called(rhBin, 'curl').some((c) => c.includes('rhubarb')) && has(rhBin, '  ok    Rhubarb 1.14.0 (Rosetta 2) (left as it is)'), rhBin);

  console.log('\n== a changed add-on download');
  const b = mac();
  const badAddon = run(b, { STUB_ADDON: 'addon-changed.py' });
  check('refused with its line, nothing installed, Blender not run with it, no how-to-start line', !badAddon.out.includes(DONE) && has(badAddon, '  warn  the MCP for Blender add-on download did not match its checksum; refused, nothing installed') && !existsSync(path.join(b.addons, 'blender_mcp.py')) && called(badAddon, 'Blender -b').length === 1 && !called(badAddon, 'bpy').length, badAddon);
  check('…the rest goes on (Rhubarb installed), and the script exits 1', existsSync(path.join(b.rhubarb, 'rhubarb')) && badAddon.code === 1);

  console.log('\n== a changed Rhubarb download');
  const c = mac();
  const badRh = run(c, { STUB_RHUBARB: 'rhubarb-changed.zip' });
  check('refused with its line, nothing installed', has(badRh, '  warn  the Rhubarb download did not match its checksum; refused, nothing installed') && !existsSync(c.rhubarb) && !called(badRh, 'ditto').length, badRh);
  check('…the add-on still installed, exit 1', has(badRh, OK_ADDON) && badRh.code === 1);

  console.log('\n== a server already set up');
  for (const [fixture, args] of [['ours', 'mcp-for-blender'], ['oldname', 'blender-mcp']]) {
    const r = run(mac(), { STUB_MCP: fixture });
    const calls = r.calls.filter((x) => x.startsWith('claude mcp ') && !x.startsWith('claude mcp get'));
    check(`this app's earlier one (uvx ${args}, user scope): removed and added pinned, once`, calls.length === 2 && calls[0] === 'claude mcp remove -s user blender' && calls[1].includes(`"args": ["${PINS.SERVER_PKG}"]`) && has(r, '  ok    updated the blender MCP server to the pinned version 2.6.7'), { calls, out: r.out });
  }
  for (const [fixture, scope] of [['custom', 'local'], ['pinned-telemetry', 'user']]) {
    const r = run(mac(), { STUB_MCP: fixture });
    check(`set up by hand (${fixture}): left, with the two commands`, !r.calls.some((x) => /^claude mcp (add|remove)/.test(x)) && r.out.includes(`  warn  the blender MCP server was set up by hand, not as mcp-for-blender@2.6.7 with telemetry off; left as it is. To change it:  claude mcp remove -s ${scope} blender  then  claude mcp add-json -s user blender '{"type": "stdio"`), r);
  }

  console.log('\n== another version of the add-on in Blender');
  const d = mac();
  mkdirSync(d.addons, { recursive: true });
  writeFileSync(path.join(d.addons, 'blender_mcp.py'), '# the owner\'s newer add-on\n');
  const other = run(d);
  check('left as it is, with its line; no download, no enable, no save', readFileSync(path.join(d.addons, 'blender_mcp.py'), 'utf8') === '# the owner\'s newer add-on\n' && has(other, `  warn  a different version of the add-on is installed (${path.join(d.addons, 'blender_mcp.py')}); left as it is. This app was checked with commit 4cae3ff`) && !called(other, 'curl').some((x) => x.includes('addon.py')) && !called(other, 'bpy').length, other);
  check('…not a failure: exits 0, and no how-to-start line', other.code === 0 && !other.out.includes(DONE), other.out);
  for (const [what, file, text] of [
    ['a manual install as addon.py, under the old name', path.join('scripts', 'addons', 'addon.py'), 'bl_info = {\n    \'name\': \'Blender MCP\',\n}\n'],
    ['an extension (Blender 4.2+)', path.join('extensions', 'user_default', 'mcp_for_blender', '__init__.py'), 'bl_info = {"name" : "MCP for Blender"}\n'],
  ]) {
    const m = mac();
    mkdirSync(path.dirname(path.join(m.user, file)), { recursive: true });
    writeFileSync(path.join(m.user, file), text);
    const r = run(m);
    check(`${what}: left as it is with its line, ours not added, nothing enabled or saved`, has(r, `  warn  a different version of the add-on is installed (${path.join(m.user, file)}); left as it is. This app was checked with commit 4cae3ff`) && !existsSync(path.join(m.addons, 'blender_mcp.py')) && !called(r, 'bpy').length && !called(r, 'curl').some((x) => x.includes('addon.py')), r);
  }
  const notOurs = mac();
  mkdirSync(notOurs.addons, { recursive: true });
  writeFileSync(path.join(notOurs.addons, 'my_tools.py'), 'bl_info = {"name": "My tools"}  # mentions MCP for Blender in a comment\n');
  check('another add-on that only mentions the name: not taken for it', has(run(notOurs), OK_ADDON) && existsSync(path.join(notOurs.addons, 'blender_mcp.py')));
  const direct = spawnSync(BLENDER, ['-b', '--python-exit-code', '1', '-noaudio', '-P', path.join(app, 'scripts', 'blender', 'enable-addon.py'), '--', path.join(fix, 'addon-changed.py'), ADDON_SHA], {
    encoding: 'utf8', env: { PATH: `${bin}:/usr/bin:/bin`, CALLS, FAKE_BPY: fakeBpy, FAKE_BPY_USER: mac().user, FAKE_BPY_STATE: path.join(root, 'direct.json'), PYTHONDONTWRITEBYTECODE: '1' } as unknown as NodeJS.ProcessEnv,
  });
  check('enable-addon.py itself refuses a file whose sha256 is not the pin', /^HH_ADDON refused .*addon-changed\.py$/m.test(direct.stdout) && !existsSync(path.join(root, 'direct.json')), direct.stdout);

  console.log('\n== a Blender just upgraded');
  const up = mac();
  const notYet = run(up, { FAKE_BPY_PREV: '1' });
  check('it offers the previous version\'s settings and has none of its own: nothing changed, the open-once line', has(notYet, '  todo  open Blender once (load your previous settings if it offers), then ./setup.sh again') && !existsSync(up.addons) && !called(notYet, 'bpy').length && !called(notYet, 'curl').some((x) => x.includes('addon.py')) && !notYet.out.includes(DONE), notYet);
  mkdirSync(path.join(up.user, 'config'), { recursive: true });
  writeFileSync(path.join(up.user, 'config', 'userpref.blend'), '');
  check('…opened once (its preferences saved): installed', has(run(up, { FAKE_BPY_PREV: '1' }), OK_ADDON));

  console.log('\n== claude mcp get never answers');
  const silent = run(mac(), { STUB_MCP: 'hang', HH_BLENDER_TIMEOUT_S: '1' });
  check('the time limit ends it: left as it is with its line, nothing added', silent.secs < 15 && has(silent, '  warn  claude mcp get blender gave no answer; the blender MCP server is left as it is: run ./setup.sh again') && !called(silent, 'claude mcp add').length && silent.code === 1, silent);

  console.log('\n== Blender hangs');
  const hung = run(mac(), { STUB_HANG: '1', HH_BLENDER_TIMEOUT_S: '1' });
  check('the time limit ends it: the manual step, the rest goes on, exit 1', hung.secs < 15 && has(hung, TODO_ADDON) && has(hung, '  ok    Rhubarb 1.14.0 (Rosetta 2)') && hung.code === 1, hung);

  console.log('\n== no Rosetta 2');
  const e = mac();
  const noRosetta = run(e, { STUB_ROSETTA: '0' });
  check('Rhubarb installed, the softwareupdate line said and never run', existsSync(path.join(e.rhubarb, 'rhubarb')) && has(noRosetta, '  todo  Rhubarb needs Rosetta 2: run  softwareupdate --install-rosetta --agree-to-license  (asks for your password), then ./setup.sh') && !called(noRosetta, 'softwareupdate').length && noRosetta.code === 0, noRosetta);
  const intel = run(mac(), { STUB_ARCH: 'x86_64', STUB_ROSETTA: '0' });
  check('an Intel Mac: no Rosetta check, no Rosetta in the line', !called(intel, 'arch').length && has(intel, '  ok    Rhubarb 1.14.0'), intel);

  console.log('\n== Linux');
  const f = mac();
  const linux = run(f, { STUB_OS: 'Linux' });
  check('Rhubarb: the warn line, no download, nothing in the HOME', has(linux, '  warn  Rhubarb is not installed by setup here: https://github.com/DanielSWolf/rhubarb-lip-sync/releases, then set RHUBARB_BIN in .env.local (lip-sync falls back to open/close without it)') && !called(linux, 'curl').some((x) => x.includes('rhubarb')) && !existsSync(path.join(f.home, 'Library')), linux);
  check('…the server and the add-on as on a Mac', has(linux, OK_ADDON) && called(linux, 'claude mcp add-json').length === 1 && linux.code === 0, linux.out);

  console.log('\n== the keys');
  const all = outputs.join('\n');
  check('no key from the environment or .env.local in any output or call', Object.values(SENTINELS).every((s) => !all.includes(s)));
}

function readScripts(): void {
  console.log('\n== setup.sh and mac-setup.sh');
  const setup = readFileSync(path.resolve('setup.sh'), 'utf8');
  const step7 = /# ---- 7\. Blender[^\n]*\n([\s\S]*?)\n# ---- done/.exec(setup)?.[1] ?? '';
  const [found, missing] = step7.split(/\nelse\n/);
  check('step 7 runs scripts/blender-setup.sh only when Blender is found, its failure a warn', /^if \[ -n "\$BLENDER_FOUND" \]; then\n/.test(found ?? '') && found.includes('  bash scripts/blender-setup.sh "$BLENDER_EXE" || say "  warn  the Blender steps did not finish (see above); the rest of the app is set up"') && setup.split('bash scripts/blender-setup.sh').length === 2, step7);
  check('…Blender missing: exactly one line', (missing ?? '').trim().split('\n').length === 2 && missing.trim().startsWith('say "  skip  the Blender MCP server, its add-on and Rhubarb need Blender: run ./setup.sh again after installing it"') && missing.trim().endsWith('fi'), missing);
  check('BLENDER_EXE: the program inside Blender.app', setup.includes('if [ "$BLENDER_FOUND" = /Applications/Blender.app ]; then BLENDER_EXE=/Applications/Blender.app/Contents/MacOS/Blender; else BLENDER_EXE="$BLENDER_FOUND"; fi'));
  check('setup.sh leaves the how-to-start line to blender-setup.sh', !setup.includes('"MCP for Blender" tab'));
  const fromLocal = setup.split('\n').find((l) => l.startsWith('[ -n "${BLENDER_BIN:-}" ] || ')) ?? '';
  const envDir = path.join(root, 'envlocal');
  mkdirSync(envDir, { recursive: true });
  /** the line as setup.sh runs it (set -euo pipefail), in a folder with `envLocal` as .env.local (none if undefined) */
  const read = (envLocal: string | undefined, env: Record<string, string> = {}) => {
    rmSync(path.join(envDir, '.env.local'), { force: true });
    if (envLocal !== undefined) writeFileSync(path.join(envDir, '.env.local'), envLocal);
    const r = spawnSync('/bin/bash', ['-c', `set -euo pipefail\n${fromLocal}\nprintf 'ran:%s' "\${BLENDER_BIN:-}"`], { cwd: envDir, encoding: 'utf8', env: { PATH: '/usr/bin:/bin', HOME: '/Users/k', ...env } as unknown as NodeJS.ProcessEnv });
    return `${r.status} ${r.stdout}`;
  };
  check('setup.sh\'s BLENDER_BIN line under set -euo pipefail: no .env.local (a fresh copy) goes on', read(undefined) === '0 ran:', { line: fromLocal, got: read(undefined) });
  check('…a .env.local without the line goes on', read('# BLENDER_BIN=/not/this\nHARNESS_PORT=8800\n') === '0 ran:', read('# BLENDER_BIN=/not/this\nHARNESS_PORT=8800\n'));
  check('…the line: its value, quotes off', read('BLENDER_BIN="/Applications/Blender 4.5.app/Contents/MacOS/Blender"\n') === '0 ran:/Applications/Blender 4.5.app/Contents/MacOS/Blender');
  check('…a trailing # comment off, ~/ the HOME, the last line counts', read('BLENDER_BIN=/not/this\nBLENDER_BIN=~/Apps/Blender.app/Contents/MacOS/Blender  # 4.5 LTS\n') === '0 ran:/Users/k/Apps/Blender.app/Contents/MacOS/Blender', read('BLENDER_BIN=~/Apps/Blender.app/Contents/MacOS/Blender  # 4.5 LTS\n'));
  check('…the environment first', read('BLENDER_BIN=/not/this\n', { BLENDER_BIN: '/env/Blender' }) === '0 ran:/env/Blender');
  const macSetup = readFileSync(path.resolve('scripts', 'mac-setup.sh'), 'utf8');
  check('mac-setup.sh: no server or add-on step left, ./setup.sh still run', !macSetup.includes('add-json') && !macSetup.includes('addon.py') && !macSetup.includes('ADDON_') && macSetup.includes('./setup.sh'));
}

Promise.resolve().then(main).then(readScripts).then(() => console.log(`\n${checks} checks ok`))
  .catch((e) => { console.error(e); process.exitCode = 1; })
  .finally(() => rmSync(root, { recursive: true, force: true }));
