// npm run blender-guard:test
// The Blender guard (scripts/blender-code-guard-hook.py, src/server/claude/blenderGuard.ts): the hook run as the CLI runs
// it, on inputs shaped like the real one (tool mcp__blender__execute_blender_code, tool_input {code, user_prompt}), with
// the allowed folders of a temp film, studio and library (an assets link among them). Each rule refuses with its reason
// and its line; allowed code prints nothing; any error is a refusal; a sub-agent's call is checked alike; Blender MCP's
// paid tools are always refused; a thread with no folders (a film not on Blender) has every Blender tool refused; each
// call is one log line with a hash, never the code. Then the folders a start gets (blenderRoots, with the registry and
// the brief injected), the switch and the environment. Temp folder deleted after; never a real film or Blender.
import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, rmSync, symlinkSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import os from 'node:os';
import path from 'node:path';
import { hookPython } from '../src/server/claude/almaSettings';
import { blenderGuardOn, blenderRoots, withBlenderEnv } from '../src/server/claude/blenderGuard';

const root = realpathSync(mkdtempSync(path.join(os.tmpdir(), 'blender-guard-test-')));
const HOOK = path.resolve('scripts', 'blender-code-guard-hook.py');
const drive = path.join(root, 'drive');                  // the external drive
const studio = path.join(root, 'studio');
const assets = path.join(studio, 'assets');              // a link to the drive, as in the studio
const film = path.join(assets, 'films', 'anna');         // the film, through the link
const library = path.join(assets, 'library');
const LOG = path.join(root, 'harness', 'blender-guard.log');
mkdirSync(path.join(drive, 'films', 'anna', 'blender', 'sets'), { recursive: true });
mkdirSync(path.join(drive, 'library', 'models'), { recursive: true });
mkdirSync(path.join(studio, 'scratch.nosync'), { recursive: true });
mkdirSync(path.dirname(LOG), { recursive: true });
symlinkSync(drive, assets);
const ROOTS = [path.join(film, 'blender'), path.join(film, 'cast', '*', 'model'), path.join(studio, 'scratch.nosync'), path.join(library, 'models')];

let checks = 0;
function check(what: string, ok: boolean, got?: unknown): void {
  checks++;
  if (!ok) { console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got).slice(0, 900)}`}`); throw new Error(`failed: ${what}`); }
  console.log(`ok · ${what}`);
}

const base = { session_id: 's1', transcript_path: '/t.jsonl', cwd: studio, permission_mode: 'bypassPermissions', hook_event_name: 'PreToolUse', tool_use_id: 'toolu_1' };
const codeCall = (code: unknown, more: object = {}) => ({ ...base, tool_name: 'mcp__blender__execute_blender_code', tool_input: { code, user_prompt: 'x' }, ...more });
type Run = { code: number | null; out: string; reason?: string };
/** The hook as the CLI runs it: the input on stdin, the log as its argument; roots null leaves the variable out. */
function run(input: unknown, roots: string | null = JSON.stringify(ROOTS), log = LOG): Run {
  const env: Record<string, string> = { PATH: '/usr/bin:/bin', PYTHONDONTWRITEBYTECODE: '1' };
  if (roots !== null) env.HARNESS_BLENDER_ROOTS = roots;
  const r = spawnSync(hookPython(), [HOOK, log], { input: typeof input === 'string' ? input : JSON.stringify(input), env: env as unknown as NodeJS.ProcessEnv, encoding: 'utf8' });
  let reason: string | undefined;
  try { reason = r.stdout ? JSON.parse(r.stdout).hookSpecificOutput.permissionDecisionReason : undefined; } catch { reason = undefined; }
  return { code: r.status, out: r.stdout, reason };
}
const denied = (r: Run) => r.code === 0 && JSON.parse(r.out || '{}').hookSpecificOutput?.permissionDecision === 'deny' && JSON.parse(r.out).hookSpecificOutput.hookEventName === 'PreToolUse';
const allowed = (r: Run) => r.code === 0 && r.out === '';
const logLines = () => (existsSync(LOG) ? readFileSync(LOG, 'utf8').trim().split('\n').filter(Boolean).map((l) => JSON.parse(l)) : []);

// [what, code, the rule ids refused (none: allowed), a piece of the reason]
const REFUSED: [string, string, string[], string][] = [
  ['render: bpy.ops.render.render', 'import bpy\nbpy.ops.render.render(write_still=True)', ['render'], 'line 2: renders never go through Blender MCP (bpy.ops.render.render)'],
  ['render: an alias of bpy.ops.render', 'import bpy\nr = bpy.ops.render\nr.render()', ['render'], 'line 2: renders never go through Blender MCP'],
  ['render: opengl through an alias of bpy.ops', 'from bpy import ops\nops.render.opengl()', ['render'], 'renders never go through Blender MCP'],
  ['process: import subprocess', 'import subprocess\nsubprocess.run(["ls"])', ['process'], 'line 1: starting or stopping other programs is not allowed (subprocess)'],
  ['process: os.system', 'import os\nos.system("ls")', ['process'], 'line 2: starting or stopping other programs is not allowed (os.system)'],
  ['process: from os import execv as go', 'from os import execv as go\ngo("x", [])', ['process'], 'os.execv'],
  ['process: os.posix_spawnp', 'import os\nos.posix_spawnp("x", ["x"], {})', ['process'], 'os.posix_spawnp'],
  ['process: multiprocessing', 'import multiprocessing', ['process'], 'multiprocessing'],
  ['network: socket', 'import socket', ['network'], 'line 1: network access is not allowed from Blender (socket)'],
  ['network: urllib.request', 'from urllib.request import urlopen', ['network'], 'network access is not allowed'],
  ['network: requests', 'import requests as r', ['network'], 'requests'],
  ['network: asyncio', 'import asyncio', ['network'], 'asyncio'],
  ['network: wm.url_open', 'import bpy\nbpy.ops.wm.url_open(url="https://x")', ['network'], 'bpy.ops.wm.url_open'],
  ['delete: os.remove (on an allowed path)', `import os\nos.remove("${film}/blender/a.blend")`, ['delete'], 'line 2: deleting or moving files is not allowed (os.remove)'],
  ['delete: shutil.rmtree', 'import shutil\nshutil.rmtree("x")', ['delete'], 'shutil.rmtree'],
  ['delete: shutil.move', 'import shutil\nshutil.move("a", "b")', ['delete'], 'shutil.move'],
  ['delete: Path(...).unlink()', 'from pathlib import Path\nPath("x").unlink()', ['delete'], '.unlink()'],
  ['delete: os.replace', 'import os\nos.replace("a", "b")', ['delete'], 'os.replace'],
  ['quit: wm.quit_blender', 'import bpy\nbpy.ops.wm.quit_blender()', ['quit'], 'line 2: quitting Blender is not allowed (bpy.ops.wm.quit_blender)'],
  ['quit: os._exit', 'import os\nos._exit(0)', ['quit'], 'os._exit'],
  ['dynamic: exec', 'exec("print(1)")', ['dynamic'], 'line 1: code that builds or reaches other code cannot be checked (exec)'],
  ['dynamic: __import__ of a built name', '__import__("sub" + "process")', ['dynamic'], '__import__'],
  ['dynamic: getattr on os', 'import os\ngetattr(os, "sys" + "tem")("ls")', ['dynamic'], 'getattr(os, ...)'],
  ['dynamic: importlib', 'import importlib', ['dynamic'], 'importlib'],
  ['dynamic: __subclasses__', '().__class__.__base__.__subclasses__()', ['dynamic'], '__subclasses__'],
  ['dynamic: bpy.utils.execfile', 'import bpy\nbpy.utils.execfile("x.py")', ['dynamic'], 'bpy.utils.execfile'],
  ['dynamic: a text block run as a script', 'import bpy\nbpy.ops.text.run_script()', ['dynamic'], 'bpy.ops.text.run_script'],
  ['dynamic: from os import * (the names it brings cannot be read)', 'from os import *\nsystem("ls")', ['dynamic'], 'from os import *'],
  ['dynamic: sys.modules', 'import sys\nsys.modules["os"]', ['dynamic'], 'sys.modules'],
  ['paths: outside the folders', 'import bpy\nbpy.ops.wm.save_as_mainfile(filepath="/Users/k/Desktop/out.blend")', ['paths'], 'line 2: "/Users/k/Desktop/out.blend" is outside the folders Blender may use: <film>/blender/, <film>/cast/<character>/model/, studio/scratch.nosync/, <library>/models/. Save under one of them.'],
  ['paths: ~/', 'open("~/x.txt", "w")', ['paths'], '"~/x.txt" is outside the folders'],
  ['paths: ".." that climbs out of a root', `open("${film}/blender/../../x.blend", "w")`, ['paths'], 'is outside the folders'],
  ['paths: "*" is one folder, never none', `open("${film}/cast/model/x.blend", "w")`, ['paths'], 'is outside the folders'],
  ['paths: the film folder itself is not a root', `open("${film}/brief.md", "w")`, ['paths'], 'is outside the folders'],
  ['paths: the first part of an f-string', 'x = 1\nopen(f"/etc/{x}.txt", "w")', ['paths'], 'line 2: "/etc/" is outside'],
  ['paths: a Blender "//" path that climbs', 'import bpy\nbpy.ops.wm.save_as_mainfile(filepath="//../../x.blend")', ['paths'], '"//../../x.blend" is outside'],
  ['unseen: os.path.expanduser', 'import os\nos.path.expanduser("x")', ['unseen'], 'builds a path the guard cannot see (os.path.expanduser)'],
  ['unseen: os.environ', 'import os\nos.environ.get("HOME")', ['unseen'], 'os.environ'],
  ['unseen: tempfile', 'import tempfile', ['unseen'], 'tempfile'],
  ['unseen: Path.home()', 'from pathlib import Path\nPath.home()', ['unseen'], 'Path.home'],
  ['unseen: bpy.app.tempdir', 'import bpy\nbpy.app.tempdir', ['unseen'], 'bpy.app.tempdir'],
  ['unreadable: a syntax error', 'def (', ['unreadable'], 'line 1: the guard could not read this code (not valid Python'],
  ['several at once, every one named', 'import socket\nimport subprocess\nimport bpy\nbpy.ops.render.render()', ['network', 'process', 'render'], 'refused, 3 problems'],
];
const ALLOWED: [string, string][] = [
  ['bpy edits: a cube, a modifier, a material, a datablock removed', 'import bpy\nbpy.ops.mesh.primitive_cube_add(size=2)\nob = bpy.context.active_object\nob.modifiers.new("b", "BEVEL")\nm = bpy.data.materials.new("Red")\nm.diffuse_color = (1, 0, 0, 1)\nob.data.materials.append(m)\nbpy.data.meshes.remove(bpy.data.meshes["Old"])\nbpy.context.scene.render.resolution_x = 1920'],
  ['save_as_mainfile under <film>/blender/', `import bpy\nbpy.ops.wm.save_as_mainfile(filepath="${film}/blender/sets/L01-set-v1.blend")`],
  ['the same film through the drive, not the link', `import bpy\nbpy.ops.wm.save_as_mainfile(filepath="${drive}/films/anna/blender/sets/L01-set-v1.blend")`],
  ['a .glb export under a character\'s model/v1/', `import bpy\nbpy.ops.export_scene.gltf(filepath="${film}/cast/C01-anna/model/v1/C01-anna-v1.glb")`],
  ['an import from model/source/', `import bpy\nbpy.ops.import_scene.gltf(filepath="${film}/cast/C01-anna/model/source/anna.glb")`],
  ['a save under <library>/models/ and one under scratch.nosync/', `import bpy\nbpy.ops.wm.save_as_mainfile(filepath="${library}/models/anna/v2/anna-v2.blend")\nbpy.ops.wm.save_as_mainfile(filepath="${studio}/scratch.nosync/try.blend")`],
  ['save_mainfile with no path', 'import bpy\nbpy.ops.wm.save_mainfile()'],
  ['a // path', 'import bpy\nimg = bpy.data.images.load("//textures/x.png")'],
  ['"subprocess" in a comment and in a plain string', '# never use subprocess here\nnote = "subprocess is not allowed"\nprint(note)'],
  ['os, shutil.copy2, json, math, pathlib on allowed paths', `import os, shutil, json, math, random\nfrom pathlib import Path\nos.makedirs("${film}/blender/sets", exist_ok=True)\nshutil.copy2("${film}/blender/a.blend", "${film}/blender/a-v2.blend")\np = Path("${studio}/scratch.nosync") / "x.json"\nprint(json.dumps({"a": math.pi * random.random()}))`],
  ['a path built after a value (an f-string, a "+")', 'root = bpy.path.abspath("//")\nf"{root}/sets/x.blend"\nroot + "/sets/x.blend"'],
  ['a render setting is not a render', 'import bpy\nbpy.context.scene.render.engine = "BLENDER_EEVEE_NEXT"\nbpy.ops.render.view_show()'],
];

function main(): void {
  console.log('\n== execute_blender_code: refused, each with its reason and line');
  for (const [what, code, rules, said] of REFUSED) {
    const before = logLines().length;
    const r = run(codeCall(code));
    const line = logLines()[before];
    check(`${what}: refused`, denied(r) && !!r.reason?.includes(said) && JSON.stringify(line?.rules) === JSON.stringify([...rules].sort()), { reason: r.reason, rules: line?.rules });
  }
  const many = run(codeCall(Array.from({ length: 12 }, (_, i) => `import socket as s${i}`).join('\n')));
  check('more than 10 problems: the first 10, then "and 2 more"', denied(many) && many.reason!.includes('refused, 12 problems') && many.reason!.includes('- and 2 more.') && !many.reason!.includes('line 11:'), many.reason);
  check('a refusal ends with what to do and the switch', !!many.reason?.endsWith('Fix these and send the code again. (HARNESS_BLENDER_GUARD=off in .env.local switches the guard off.)'));

  console.log('\n== execute_blender_code: allowed, nothing printed');
  for (const [what, code] of ALLOWED) {
    const r = run(codeCall(code));
    check(`${what}: allowed`, allowed(r), r);
  }
  check('a sub-agent\'s call (agent_id) is checked like hers', denied(run(codeCall('import socket', { agent_id: 'a1', agent_type: 'modeler' }))) && allowed(run(codeCall('x = 1', { agent_id: 'a1' }))));
  check('the server under its other name (blender-mcp) is checked too', denied(run({ ...codeCall('import socket'), tool_name: 'mcp__blender-mcp__execute_blender_code' })));

  console.log('\n== fails closed: every error is a refusal, exit 0');
  for (const [what, input, roots] of [
    ['not JSON', 'not json', undefined],
    ['empty input', '', undefined],
    ['a list', '[1]', undefined],
    ['tool_input a string', JSON.stringify({ ...base, tool_name: 'mcp__blender__execute_blender_code', tool_input: 'x' }), undefined],
    ['no code', JSON.stringify({ ...base, tool_name: 'mcp__blender__execute_blender_code', tool_input: {} }), undefined],
    ['code not a string', JSON.stringify(codeCall(42)), undefined],
    ['code over 200,000 characters', JSON.stringify(codeCall(`x = 1\n${'#'.repeat(200_000)}`)), undefined],
    ['the folders not JSON', JSON.stringify(codeCall('x = 1')), 'nope'],
    ['the folders not absolute', JSON.stringify(codeCall('x = 1')), '["films/x"]'],
    ['no folders at all', JSON.stringify(codeCall('x = 1')), '[]'],
  ] as const) {
    const r = run(input, roots ?? JSON.stringify(ROOTS));
    check(`${what}: refused, with a reason`, denied(r) && !!r.reason?.startsWith('Blender guard: refused'), r);
  }
  check('code over 200,000 characters: "send it in parts"', !!run(codeCall('#'.repeat(200_001))).reason?.includes('too long to check; send it in parts'));
  check('bad folders: "start Alma again"', !!run(codeCall('x = 1'), 'nope').reason?.includes('the guard has no allowed folders; start Alma again'));

  console.log('\n== the other Blender MCP tools');
  for (const tool of ['generate_3d', 'generate_image', 'generate_video', 'generate_gaussian_world']) {
    const r = run({ ...base, tool_name: `mcp__blender__${tool}`, tool_input: { prompt: 'a chair' } });
    check(`${tool}: refused, money goes through fal`, denied(r) && !!r.reason?.includes(`${tool} spends money outside fal and the quote cards`), r.reason);
  }
  check('render_cloud: refused, renders go through the kit', !!run({ ...base, tool_name: 'mcp__blender__render_cloud', tool_input: {} }).reason?.includes('never a paid cloud render'));
  check('look, get_scene_info, import_asset: allowed', ['look', 'get_scene_info', 'import_asset'].every((t) => allowed(run({ ...base, tool_name: `mcp__blender__${t}`, tool_input: {} }))));

  console.log('\n== a thread whose film is not on Blender (no folders): every Blender tool refused');
  for (const tool of ['execute_blender_code', 'get_scene_info', 'look']) {
    const r = run({ ...base, tool_name: `mcp__blender__${tool}`, tool_input: { code: 'x = 1' } }, null);
    check(`${tool}: refused, "not on Blender"`, denied(r) && !!r.reason?.includes('this film is not on Blender, so Blender tools are off for it'), r.reason);
  }

  console.log('\n== the log');
  const n = logLines().length;
  const secret = 'import bpy  # the secret words\nbpy.ops.mesh.primitive_cube_add()';
  run(codeCall(secret, { agent_id: 'a9' }));
  run(codeCall('import socket\n'));
  const [ok, no] = logLines().slice(n);
  const text = readFileSync(LOG, 'utf8');
  check('an allowed call: one line, every field, a hash and never the code',
    ok?.decision === 'allow' && ok.tool === 'execute_blender_code' && ok.session_id === 's1' && ok.agent_id === 'a9' && JSON.stringify(ok.rules) === '[]' && JSON.stringify(ok.reasons) === '[]'
    && ok.code_chars === secret.length && ok.code_sha256 === createHash('sha256').update(secret).digest('hex') && ok.first_line === 'import bpy # the secret words' && typeof ok.at === 'string'
    && !text.includes('primitive_cube_add'), ok);
  check('a refused call: one line with its rules and reasons, agent_id null', no?.decision === 'deny' && JSON.stringify(no.rules) === '["network"]' && no.reasons[0].startsWith('network access') && no.agent_id === null, no);
  check('a log that cannot be written: the same decisions', denied(run(codeCall('import socket'), JSON.stringify(ROOTS), '/dev/null/x.log')) && allowed(run(codeCall('x = 1'), JSON.stringify(ROOTS), '/dev/null/x.log')));
  writeFileSync(LOG, `${'x'.repeat(5 * 1024 * 1024 + 1)}\n`);
  run(codeCall('x = 1'));
  check('a log over 5 MB is moved to .1 first', existsSync(`${LOG}.1`) && logLines().length === 1);
}

async function roots(): Promise<void> {
  console.log('\n== the folders a start gets (blenderRoots)');
  const deps = (brief: string | undefined) => ({ folder: async (s: string) => (s === 'anna' ? film : undefined), readBrief: async () => brief, studio, library });
  const filmRoots = [path.join(film, 'blender'), path.join(film, 'cast', '*', 'model'), path.join(studio, 'scratch.nosync'), path.join(library, 'models')];
  check('a Higgsfield brief: none', (await blenderRoots('anna', deps('# Anna\n\n- Video: Higgsfield\n'))) === undefined);
  check('a brief with no Video line: none', (await blenderRoots('anna', deps('# Anna\n'))) === undefined);
  check('"- Video: Blender, style blocky": the four film folders', JSON.stringify(await blenderRoots('anna', deps('# Anna\n\n- Video: Blender, style blocky\n'))) === JSON.stringify(filmRoots));
  check('a Higgsfield film with "- Video for S3: Blender": the film folders', JSON.stringify(await blenderRoots('anna', deps('# Anna\n\n- Video for S3: Blender\n'))) === JSON.stringify(filmRoots));
  check('the library thread: scratch.nosync and the library\'s models', JSON.stringify(await blenderRoots('library', deps(undefined))) === JSON.stringify([path.join(studio, 'scratch.nosync'), path.join(library, 'models')]));
  check('a brief that cannot be read: none', (await blenderRoots('anna', deps(undefined))) === undefined);
  check('a film the registry does not know: none', (await blenderRoots('other', deps('- Video: Blender, style blocky\n'))) === undefined);

  console.log('\n== the switch and the environment');
  check('on unset and "on"; off by "off" and " off "', blenderGuardOn({}) && blenderGuardOn({ HARNESS_BLENDER_GUARD: 'on' }) && !blenderGuardOn({ HARNESS_BLENDER_GUARD: 'off' }) && !blenderGuardOn({ HARNESS_BLENDER_GUARD: ' off ' }));
  const set = withBlenderEnv({ PATH: '/bin' } as Record<string, string | undefined>, filmRoots);
  check('folders: the variable is their JSON', set.HARNESS_BLENDER_ROOTS === JSON.stringify(filmRoots) && set.PATH === '/bin');
  const none = withBlenderEnv({ PATH: '/bin', HARNESS_BLENDER_ROOTS: '["/x"]' } as Record<string, string | undefined>, undefined);
  check('no folders: the variable is taken out (one left in the server\'s own environment too)', !('HARNESS_BLENDER_ROOTS' in none) && none.PATH === '/bin');
}

Promise.resolve().then(main).then(roots).then(() => console.log(`\n${checks} checks ok`))
  .catch((e) => { console.error(e); process.exitCode = 1; })
  .finally(() => rmSync(root, { recursive: true, force: true }));
