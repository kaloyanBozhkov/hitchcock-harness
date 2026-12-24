// npm run alma-start:test            (add -- --against main to compare the guard-only start with main's no-hook start)
// The one settings file of an Alma start (src/server/claude/almaSettings.ts): the builder for each
// combination of the four hooks (the foreground cap, her sub-agents in the background, the flow's card after a
// compaction, the Blender guard), the standing text, the switches, the sub-agents' hook script
// (scripts/agents-background-hook.py) on sample inputs shaped like the real one (Claude Code 2.1.346: tool "Agent",
// boolean run_in_background), and starts through a stand-in CLI that records its arguments and environment: exactly one
// --settings, holding the hooks that apply; the Blender guard's folders only on a Blender film and the library thread
// (the guard's own cases are in blender-guard:test). The model of a start (src/server/claude/model.ts): Fable with an Opus
// fallback on those two when no model is chosen, the choice when there is one, nothing on any other film; the header's
// change told to the running CLI, and her Blender agents' model by the same hook script. In a temp folder (deleted after); never a real Alma, never the
// real setting, never a write in a flow folder.
//
// --against <ref>: the same start with the other hooks off (a Higgsfield film: the guard alone) is also run from a copy
// of <ref> (git archive into the temp folder, this repo's node_modules linked), and both recordings, the temp and repo
// paths replaced by placeholders, must be equal but for the one --settings with the guard alone (a ref from before the
// guard starts with none; one with the guard is equal byte for byte).
// ALMA_START_DUMP=<file> (used by that copy): only that start, its recording and its settings file written to the file.
// the standing text differs from main's on purpose (the spend rules left to the flow, notes named
// without a version): the --against check masks the standing text in both recordings and compares the rest byte for
// byte, and the standing text itself is compared with the intended one, scripts/fixtures/alma-standing.txt (with v3.3
// live; ALMA_STANDING_WRITE=1 writes it again after a change made on purpose).
import { spawnSync } from 'node:child_process';
import { chmodSync, existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, realpathSync, rmSync, symlinkSync, writeFileSync, copyFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const REPO = path.join(__dirname, '..');
const DUMP = process.env.ALMA_START_DUMP;
const root = realpathSync(mkdtempSync(path.join(os.tmpdir(), 'alma-start-test-')));
const repo = path.join(root, 'repo');
const bin = path.join(root, 'claude-standin.mjs');
const log = path.join(root, 'standin.log');
const noCard = path.join(root, 'Film Flow v3.3 (x)');
const withCard = path.join(root, 'Film Flow v3.5 (x)');
mkdirSync(repo, { recursive: true });
mkdirSync(noCard, { recursive: true });
mkdirSync(withCard, { recursive: true });
writeFileSync(path.join(noCard, 'Film Flow v3.3.md'), '# index\n');
writeFileSync(path.join(withCard, 'Film Flow v3.5.md'), '# index\n');
writeFileSync(path.join(withCard, 'Flow v3.5 - Card.md'), '---\ntags: [x]\n---\n# Flow v3.5 · Card\n\n1. **You are the orchestrator.**\n');
process.chdir(root);
process.env.HARNESS_FILM_REPO = repo;
process.env.HARNESS_DIR = path.join(root, 'harness');
process.env.HARNESS_CLAUDE_BIN = bin;
process.env.STANDIN_LOG = log;
for (const k of ['HARNESS_ALMA_DRYRUN', 'HARNESS_ALMA_ADD_DIRS', 'HARNESS_CLAUDE_ACCOUNTS', 'HARNESS_ALMA_PERMISSIONS', 'HARNESS_ALMA_FOREGROUND_MS', 'HARNESS_ALMA_FOREGROUND_HOW', 'HARNESS_ALMA_AGENTS_BACKGROUND', 'HARNESS_RESERVE_API_KEY', 'BASH_DEFAULT_TIMEOUT_MS', 'BASH_MAX_TIMEOUT_MS', 'HARNESS_FOREGROUND_CAP_MS', 'HARNESS_FLOW_CARD', 'HARNESS_FLOW_CARD_CAP', 'HARNESS_BLENDER_ROOTS', 'HARNESS_ALMA_MODEL_FILE', 'HARNESS_ALMA_MODEL_FILM']) delete process.env[k];
// set, so the owner's .env.local (read once, never over what is set) cannot change them
process.env.HARNESS_BLENDER_GUARD = 'on';
process.env.HARNESS_DRIVE_ROOT = path.join(repo, 'assets');
process.env.HARNESS_LIBRARY = path.join(repo, 'assets', 'library');

writeFileSync(bin, `#!/usr/bin/env node
import { appendFileSync } from 'node:fs';
import { createInterface } from 'node:readline';
const sid = 'sid-' + process.pid;
const env = Object.fromEntries(Object.entries(process.env).filter(([k]) => k !== '_' && k !== 'ALMA_START_DUMP' && k !== 'OLDPWD' && k !== 'PWD' && k !== 'SHLVL').sort());
appendFileSync(process.env.STANDIN_LOG, JSON.stringify({ argv: process.argv.slice(2), env }) + '\\n');
createInterface({ input: process.stdin }).on('line', (l) => {
  const m = JSON.parse(l);
  if (m.type === 'control_request') {
    appendFileSync(process.env.STANDIN_LOG + '.control', JSON.stringify(m.request) + '\\n');
    return process.stdout.write(JSON.stringify({ type: 'control_response', response: { subtype: 'success', request_id: m.request_id } }) + '\\n');
  }
  setTimeout(() => process.stdout.write(JSON.stringify({ type: 'result', subtype: 'success', is_error: false, duration_ms: 1, session_id: sid, total_cost_usd: 0 }) + '\\n'), 10);
});
`);
chmodSync(bin, 0o755);

let checks = 0;
function check(what: string, ok: boolean, got?: unknown): void {
  checks++;
  if (!ok) { console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got).slice(0, 600)}`}`); throw new Error(`failed: ${what}`); }
  console.log(`ok · ${what}`);
}
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
async function until(ok: () => boolean, ms = 8000): Promise<boolean> {
  const t0 = Date.now();
  while (Date.now() - t0 < ms) { if (ok()) return true; await sleep(30); }
  return ok();
}
type Start = { argv: string[]; env: Record<string, string> };
const starts = (): Start[] => (existsSync(log) ? readFileSync(log, 'utf8').trim().split('\n').filter(Boolean).map((l) => JSON.parse(l)) : []);
const settingsOf = (s: Start) => s.argv.flatMap((x, i) => (x === '--settings' ? [s.argv[i + 1]] : []));
const hooksOf = (s: Start) => settingsOf(s).map((f) => JSON.parse(readFileSync(f, 'utf8')));
const matchers = (j: { hooks: { PreToolUse?: { matcher: string }[] } }) => JSON.stringify((j.hooks.PreToolUse ?? []).map((h) => h.matcher));

/** What a start says of the model: "--model fable --fallback-model opus", "" when nothing. */
const modelOf = (s: Start) => s.argv.flatMap((x, i) => (x === '--model' || x === '--fallback-model' ? [x, s.argv[i + 1]] : [])).join(' ');

/** One start of a fresh Alma with these switches (env), its recording. */
async function startWith(film: string, env: Record<string, string | undefined>): Promise<Start> {
  for (const [k, v] of Object.entries(env)) { if (v === undefined) delete process.env[k]; else process.env[k] = v; }
  const { getAlma } = await import('../src/server/claude/process');
  const n = starts().length;
  const a = getAlma(film);
  await a.send('one');
  await until(() => !a.busy && starts().length === n + 1);
  await a.close(5000);
  return starts()[n];
}
/** The other hooks off: a Higgsfield film's start carries the Blender guard alone. */
const ALL_OFF = { HARNESS_ALMA_FOREGROUND_MS: 'off', HARNESS_ALMA_AGENTS_BACKGROUND: 'off', HARNESS_FLOW_DIR: noCard };
/** The recording and its settings file (none: null), for --against. */
const dumped = (s: Start) => ({ ...s, settings: settingsOf(s).map((f) => readFileSync(f, 'utf8'))[0] ?? null });

/** The recording with this run's temp folder and repo replaced by placeholders. */
const normal = (s: Start, repoDir: string) => JSON.stringify(s).split(root).join('<root>').split(realpathSync(repoDir)).join('<harness>');

async function main(): Promise<void> {
  // the harness root (recipes.ts) is found from the working folder at import: from the repo, as the server does
  process.chdir(REPO);
  await import('../src/server/recipes');
  process.chdir(root);
  if (DUMP) {
    writeFileSync(DUMP, normal(dumped(await startWith('alma-start-a', ALL_OFF)) as unknown as Start, REPO));
    return;
  }
  const st = await import('../src/server/claude/almaSettings');
  const { almaAppendPrompt, almaStandingText } = await import('../src/server/claude/process');
  const ALMA_APPEND_PROMPT = almaAppendPrompt();
  const { CAP_LINE } = await import('../src/server/claude/foreground');
  const { cardBlock } = await import('../src/server/flow');
  const script = (n: string) => `'${st.hookPython()}' '${path.join(REPO, 'scripts', n)}'`;
  const hdir = path.join(root, 'hookdir');
  const read = (args: string[]) => (args.length === 2 ? JSON.parse(readFileSync(args[1], 'utf8')) : undefined);

  // the builder, each combination
  const NONE = { cap: false, agents: false, card: false, blender: false };
  check('none: no settings, no --settings, no file', st.almaSettings(NONE) === undefined && st.almaSettingsArgs(hdir, NONE).length === 0 && !existsSync(hdir));
  const cap = read(st.almaSettingsArgs(hdir, { ...NONE, cap: true }));
  check('cap only: one PreToolUse hook on Bash (the cap script), nothing else', JSON.stringify(cap) === JSON.stringify({ hooks: { PreToolUse: [{ matcher: 'Bash', hooks: [{ type: 'command', command: script('foreground-cap-hook.py'), timeout: 10 }] }] } }), cap);
  const card = read(st.almaSettingsArgs(hdir, { ...NONE, card: true }));
  check('card only: one SessionStart hook on "compact" (the card script), no PreToolUse', JSON.stringify(card) === JSON.stringify({ hooks: { SessionStart: [{ matcher: 'compact', hooks: [{ type: 'command', command: script('flow-card-hook.py'), timeout: 10 }] }] } }), card);
  const agents = read(st.almaSettingsArgs(hdir, { ...NONE, agents: true }));
  check('agents only: one PreToolUse hook on Agent|Task (the agents script)', JSON.stringify(agents) === JSON.stringify({ hooks: { PreToolUse: [{ matcher: 'Agent|Task', hooks: [{ type: 'command', command: script('agents-background-hook.py'), timeout: 10 }] }] } }), agents);
  const allArgs = st.almaSettingsArgs(hdir, { cap: true, agents: true, card: true, blender: false });
  const all = read(allArgs);
  check('all three: one file, PreToolUse Bash then Agent|Task, SessionStart compact',
    allArgs[0] === '--settings' && JSON.stringify(all) === JSON.stringify({ hooks: { PreToolUse: [cap.hooks.PreToolUse[0], agents.hooks.PreToolUse[0]], SessionStart: card.hooks.SessionStart } }), all);
  const guard = read(st.almaSettingsArgs(hdir, { ...NONE, blender: true }));
  check('blender only: one PreToolUse hook on every Blender MCP tool (the guard script, its log in the harness folder)',
    JSON.stringify(guard) === JSON.stringify({ hooks: { PreToolUse: [{ matcher: st.BLENDER_TOOLS, hooks: [{ type: 'command', command: `${script('blender-code-guard-hook.py')} '${path.join(hdir, 'blender-guard.log')}' || { echo "Blender guard could not run; refused." >&2; exit 2; }`, timeout: 10 }] }] } }), guard);
  const tools = new RegExp(st.BLENDER_TOOLS);
  check('the guard\'s matcher: Blender MCP under any name, never Higgsfield\'s tools',
    ['mcp__blender__execute_blender_code', 'mcp__blender-mcp__look', 'mcp__plugin_x_blender__get_scene_info', 'mcp__other__execute_blender_code', 'mcp__other__generate_3d', 'mcp__other__render_cloud'].every((t) => tools.test(t))
    && !['mcp__higgsfield__generate_video', 'mcp__higgsfield__generate_image', 'Bash', 'mcp__higgsfield__jobs_wait'].some((t) => tools.test(t)));
  const fourArgs = st.almaSettingsArgs(hdir, { cap: true, agents: true, card: true, blender: true });
  const four = read(fourArgs);
  check('all four: one file, PreToolUse Bash, Agent|Task then the guard last, SessionStart compact',
    fourArgs[1] === path.join(hdir, 'alma-hooks.cap+agents+card+blender.json') && JSON.stringify(four) === JSON.stringify({ hooks: { PreToolUse: [cap.hooks.PreToolUse[0], agents.hooks.PreToolUse[0], guard.hooks.PreToolUse[0]], SessionStart: card.hooks.SessionStart } }), four);
  check('every script named is there', ['foreground-cap-hook.py', 'agents-background-hook.py', 'flow-card-hook.py', 'blender-code-guard-hook.py'].every((n) => existsSync(path.join(REPO, 'scripts', n))));
  const files = readdirSync(hdir).sort();
  check('one file per combination, named by its parts, no temp left', JSON.stringify(files) === JSON.stringify(['alma-hooks.agents.json', 'alma-hooks.blender.json', 'alma-hooks.cap+agents+card+blender.json', 'alma-hooks.cap+agents+card.json', 'alma-hooks.cap.json', 'alma-hooks.card.json']), files);
  check('a folder that cannot be written: no --settings, no throw', st.almaSettingsArgs('/dev/null/x', { cap: true, agents: true, card: true, blender: true }).length === 0);
  const bg = await import('../src/server/claude/blenderGuard');
  check('guard: on by default and with any other word, off by the setting', bg.blenderGuardOn({}) && bg.blenderGuardOn({ HARNESS_BLENDER_GUARD: 'on' }) && !bg.blenderGuardOn({ HARNESS_BLENDER_GUARD: ' off ' }));

  // the switches and the standing text
  check('agents: on by default, off by the setting, off with permissions asked for',
    st.agentsBackground({}) && !st.agentsBackground({ HARNESS_ALMA_AGENTS_BACKGROUND: 'off' }) && !st.agentsBackground({ HARNESS_ALMA_PERMISSIONS: 'ask' }) && st.agentsBackground({ HARNESS_ALMA_AGENTS_BACKGROUND: 'on' }));
  check('standing text, all off: ALMA_APPEND_PROMPT itself', almaStandingText(undefined, false, false) === ALMA_APPEND_PROMPT);
  // the intended text, kept as a file (paths as placeholders)
  const SNAP = path.join(REPO, 'scripts', 'fixtures', 'alma-standing.txt');
  const shown = ALMA_APPEND_PROMPT.split(root).join('<root>').split(realpathSync(REPO)).join('<harness>').replace(/http:\/\/localhost:\d+/g, 'http://localhost:<port>');
  if (process.env.ALMA_STANDING_WRITE === '1') writeFileSync(SNAP, `${shown}\n`);
  check('standing text: the intended one, scripts/fixtures/alma-standing.txt, byte for byte', existsSync(SNAP) && readFileSync(SNAP, 'utf8') === `${shown}\n`, (() => { const w = existsSync(SNAP) ? readFileSync(SNAP, 'utf8') : ''; let i = 0; while (i < w.length && w[i] === shown[i]) i++; return { at: i, mine: shown.slice(i - 60, i + 120), file: w.slice(i - 60, i + 120) }; })());
  check('standing text: no spend rule of its own, no flow version, the pointer to the flow\'s Spending',
    !/Go for the video|take precedence|credits a still|one hard gate|(?:Film )?Flow v\d/.test(ALMA_APPEND_PROMPT) && /Spending is the film flow's alone/.test(ALMA_APPEND_PROMPT) && /"Spending"/.test(ALMA_APPEND_PROMPT));
  const c = { file: '/c - Card.md', text: 'CARD' };
  check('standing text, all on: the prompt, the cap line, the agents line, then the card block',
    almaStandingText(c, true, true) === `${ALMA_APPEND_PROMPT}\n${CAP_LINE}\n${st.AGENTS_LINE}\n\n${cardBlock(c.file, c.text)}`);
  check('the agents line says background, told when each finishes, end the turn', /always run in the background/.test(st.AGENTS_LINE) && /told when each one finishes/.test(st.AGENTS_LINE) && /end your turn/.test(st.AGENTS_LINE));

  // the sub-agents' hook, as the CLI runs it (input shaped like the real one)
  const run = (input: unknown, env: Record<string, string> = {}) => {
    const r = spawnSync(st.hookPython(), [path.join(REPO, 'scripts', 'agents-background-hook.py')], { input: typeof input === 'string' ? input : JSON.stringify(input), env: { PATH: '/usr/bin:/bin', ...env } as unknown as NodeJS.ProcessEnv, encoding: 'utf8' });
    return { code: r.status, out: r.stdout, err: r.stderr };
  };
  const base = { session_id: 's', transcript_path: '/t.jsonl', cwd: repo, permission_mode: 'bypassPermissions', hook_event_name: 'PreToolUse', tool_use_id: 'toolu_1' };
  const own = { description: 'faces · C01', prompt: 'do it', subagent_type: 'general-purpose' };
  const o1 = run({ ...base, tool_name: 'Agent', tool_input: own });
  const h1 = o1.out ? JSON.parse(o1.out).hookSpecificOutput : undefined;
  check('hook · her own Agent call with no flag: allow, run_in_background true, the rest of its input kept',
    o1.code === 0 && h1?.hookEventName === 'PreToolUse' && h1.permissionDecision === 'allow' && JSON.stringify(h1.updatedInput) === JSON.stringify({ ...own, run_in_background: true }), o1);
  const o2 = run({ ...base, tool_name: 'Agent', tool_input: { ...own, run_in_background: false } });
  check('hook · her own call with run_in_background false: moved to the background', JSON.parse(o2.out || '{}').hookSpecificOutput?.updatedInput?.run_in_background === true, o2);
  check('hook · the old name "Task": moved too', JSON.parse(run({ ...base, tool_name: 'Task', tool_input: own }).out || '{}').hookSpecificOutput?.updatedInput?.run_in_background === true);
  check('hook · a sub-agent\'s Agent call (agent_id): left alone', run({ ...base, agent_id: 'a1', agent_type: 'general-purpose', tool_name: 'Agent', tool_input: own }).out === '');
  check('hook · already in the background: left alone', run({ ...base, tool_name: 'Agent', tool_input: { ...own, run_in_background: true } }).out === '');
  check('hook · another tool: left alone', run({ ...base, tool_name: 'Bash', tool_input: { command: 'x' } }).out === '');
  for (const [what, input] of [['not JSON', 'not json'], ['a list', '[1]'], ['tool_input a string', JSON.stringify({ ...base, tool_name: 'Agent', tool_input: 'x' })], ['no tool_input', JSON.stringify({ ...base, tool_name: 'Agent' })], ['empty', '']] as const) {
    const r = run(input);
    check(`hook · malformed (${what}): nothing, exit 0`, r.out === '' && r.code === 0, r);
  }
  // the same hook on a thread on Blender: her Blender agents' model
  const { BLENDER_MODEL } = await import('../src/server/types');
  const choices = path.join(root, 'choices.json');
  const onBlender = { HARNESS_ALMA_MODEL_FILE: choices, HARNESS_ALMA_MODEL_FILM: 'bl' };
  /** The model the hook leaves on a call of this name (sent with Opus, as the flow says). */
  const modelFor = (description: unknown, env: Record<string, string> = onBlender, more: object = {}) => {
    const r = run({ ...base, tool_name: 'Agent', tool_input: { ...own, description, model: 'opus' }, ...more }, env);
    return r.code === 0 && r.err === '' ? (r.out ? JSON.parse(r.out).hookSpecificOutput.updatedInput.model : 'as sent') : r;
  };
  const BUILDS = ['previz · S3 boards', 'modeler · Chick', 'model · C01', 'rig · C01', 'set · L01', 'location · L01 room', 'beauty · S3', 'scene files · S1-S5', 'Blender set · L02'];
  const OTHERS = ['music · score take 3', 'take · S4 take 2', 'download · S4', 'land · S3 previz', 'voices · C02 options', 'upscale · S5 take 3', 'qc · S3', 'preset · x', 'Build the previz scene', '', 7];
  check('hook · on Blender with no choices file yet: her agents that build in Blender run on Blender\'s default model', BUILDS.every((d) => modelFor(d) === BLENDER_MODEL.id), BUILDS.map((d) => modelFor(d)));
  check('hook · …every other agent runs on the model it was sent with', OTHERS.every((d) => modelFor(d) === 'opus'), OTHERS.map((d) => modelFor(d)));
  writeFileSync(choices, JSON.stringify({ other: 'haiku', bl: 'sonnet' }));
  check('hook · the choice made in the header since: followed at the next call', modelFor('previz · S3') === 'sonnet');
  writeFileSync(choices, JSON.stringify({ other: 'haiku' }));
  check('hook · the choice taken back: the default again', modelFor('previz · S3') === BLENDER_MODEL.id);
  const already = run({ ...base, tool_name: 'Agent', tool_input: { ...own, description: 'rig · C01', run_in_background: true } }, onBlender);
  check('hook · a call already in the background: the model alone is added, the rest of its input kept',
    JSON.stringify(JSON.parse(already.out || '{}').hookSpecificOutput?.updatedInput) === JSON.stringify({ ...own, description: 'rig · C01', run_in_background: true, model: BLENDER_MODEL.id }), already);
  const stay = run({ ...base, tool_name: 'Agent', tool_input: { ...own, description: 'rig · C01' } }, { ...onBlender, HARNESS_ALMA_AGENTS_BACKGROUND: 'off' });
  check('hook · the background switched off: the model alone', JSON.stringify(JSON.parse(stay.out || '{}').hookSpecificOutput?.updatedInput) === JSON.stringify({ ...own, description: 'rig · C01', model: BLENDER_MODEL.id }), stay);
  check('hook · a sub-agent\'s own call: left alone', modelFor('previz · S3', onBlender, { agent_id: 'a1' }) === 'as sent');
  check('hook · a Higgsfield film (no variables): the model as sent', modelFor('previz · S3', {}) === 'opus');
  for (const [what, text] of [['not JSON', '{'], ['a list', '[]'], ['a model the tool does not take', '{"bl":"opus[1m]"}'], ['not a word', '{"bl":{"a":1}}']] as const) {
    writeFileSync(choices, text);
    check(`hook · a choices file that is ${what}: the model as sent, still moved to the background`, modelFor('previz · S3') === 'opus');
  }
  check('hook · a choices file that cannot be read (a folder): the model as sent', modelFor('previz · S3', { ...onBlender, HARNESS_ALMA_MODEL_FILE: root }) === 'opus');
  // the cap's hook beside it, on the same kind of input
  const capHook = (input: object) => spawnSync(st.hookPython(), [path.join(REPO, 'scripts', 'foreground-cap-hook.py')], { input: JSON.stringify(input), env: { PATH: '/usr/bin:/bin', HARNESS_FOREGROUND_CAP_MS: '60000' } as unknown as NodeJS.ProcessEnv, encoding: 'utf8' }).stdout;
  check('cap hook · her own foreground Bash: timeout at the cap; a sub-agent\'s: left alone; an Agent call: left alone',
    JSON.parse(capHook({ ...base, tool_name: 'Bash', tool_input: { command: 'sleep 90' } }) || '{}').hookSpecificOutput?.updatedInput?.timeout === 60000
    && capHook({ ...base, agent_id: 'a1', tool_name: 'Bash', tool_input: { command: 'sleep 90' } }) === '' && capHook({ ...base, tool_name: 'Agent', tool_input: own }) === '');

  // real starts through the stand-in: one --settings each, holding what applies
  const G = JSON.stringify(st.BLENDER_TOOLS);
  const noRoots = (s: Start) => !('HARNESS_BLENDER_ROOTS' in s.env);
  const noModel = (s: Start) => modelOf(s) === '' && !Object.keys(s.env).some((k) => k.startsWith('HARNESS_ALMA_MODEL_'));
  const s0 = await startWith('alma-start-a', { ...ALL_OFF, HARNESS_BLENDER_GUARD: 'off' });
  check('start, all off (the guard too): no --settings, the prompt is ALMA_APPEND_PROMPT, no hook variables',
    settingsOf(s0).length === 0 && s0.argv[s0.argv.indexOf('--append-system-prompt') + 1] === ALMA_APPEND_PROMPT && !['HARNESS_FOREGROUND_CAP_MS', 'HARNESS_FLOW_CARD', 'BASH_MAX_TIMEOUT_MS', 'HARNESS_BLENDER_ROOTS'].some((k) => k in s0.env), { argv: s0.argv.filter((x) => x.length < 200), keys: Object.keys(s0.env) });
  const sg = await startWith('alma-start-f', { ...ALL_OFF, HARNESS_BLENDER_GUARD: undefined });
  const jg = hooksOf(sg);
  check('start, a Higgsfield film with no model chosen: no --model, no --fallback-model, no model variables', noModel(sg), modelOf(sg));
  check('start, a Higgsfield film with the other hooks off: one --settings with the guard alone, no folders for it, the prompt is ALMA_APPEND_PROMPT',
    jg.length === 1 && JSON.stringify(jg[0]) === JSON.stringify(guard).split(hdir).join(path.join(root, 'harness')) && noRoots(sg) && sg.argv[sg.argv.indexOf('--append-system-prompt') + 1] === ALMA_APPEND_PROMPT, jg);
  const s1 = await startWith('alma-start-b', { HARNESS_ALMA_FOREGROUND_MS: undefined, HARNESS_ALMA_AGENTS_BACKGROUND: undefined, HARNESS_FLOW_DIR: noCard });
  const j1 = hooksOf(s1);
  check('start, the defaults (cap, agents and the guard, no card): one --settings with Bash, Agent|Task and the guard, the cap variable, both lines',
    j1.length === 1 && matchers(j1[0]) === `["Bash","Agent|Task",${G}]` && !j1[0].hooks.SessionStart && s1.env.HARNESS_FOREGROUND_CAP_MS === '60000' && noRoots(s1)
    && s1.argv[s1.argv.indexOf('--append-system-prompt') + 1] === almaStandingText(undefined, true, true), j1);
  const s2 = await startWith('alma-start-c', { HARNESS_FLOW_DIR: withCard });
  const j2 = hooksOf(s2);
  check('start, all four: one --settings with Bash, Agent|Task, the guard and SessionStart compact; the card variable; the card in the prompt',
    j2.length === 1 && matchers(j2[0]) === `["Bash","Agent|Task",${G}]` && j2[0].hooks.SessionStart?.[0]?.matcher === 'compact' && s2.env.HARNESS_FLOW_CARD === path.join(withCard, 'Flow v3.5 - Card.md') && noRoots(s2)
    && s2.argv[s2.argv.indexOf('--append-system-prompt') + 1].endsWith('1. **You are the orchestrator.**'), j2);
  const s3 = await startWith('alma-start-d', { HARNESS_ALMA_FOREGROUND_MS: 'off', HARNESS_ALMA_AGENTS_BACKGROUND: undefined, HARNESS_FLOW_DIR: withCard });
  const j3 = hooksOf(s3);
  check('start, cap off: one --settings with Agent|Task, the guard and the card, no Bash hook, no cap variable',
    j3.length === 1 && matchers(j3[0]) === `["Agent|Task",${G}]` && !!j3[0].hooks.SessionStart && !('HARNESS_FOREGROUND_CAP_MS' in s3.env) && noRoots(s3), j3);
  const s4 = await startWith('alma-start-e', { HARNESS_ALMA_FOREGROUND_MS: undefined, HARNESS_ALMA_PERMISSIONS: 'ask', HARNESS_FLOW_DIR: noCard });
  const j4 = hooksOf(s4);
  check('start, permissions asked for: the cap the env way, no agents hook, the guard alone (a deny holds in any mode); the cap line kept, no agents line',
    j4.length === 1 && matchers(j4[0]) === `[${G}]` && s4.env.BASH_MAX_TIMEOUT_MS === '60000' && s4.argv[s4.argv.indexOf('--append-system-prompt') + 1] === almaStandingText(undefined, true, false), j4);
  delete process.env.HARNESS_ALMA_PERMISSIONS;

  // a Blender film (registered in the films registry as the server finds it) and the library thread: the guard with
  // their folders; the same film with the guard off: neither
  const assets = path.join(repo, 'assets');
  const film = path.join(assets, 'films', 'alma-start-blender');
  mkdirSync(film, { recursive: true });
  writeFileSync(path.join(film, 'brief.md'), '# Blender Film\n\n- Video: Blender, style blocky\n');
  (await import('../src/server/films/registry')).invalidateRegistry();
  const shared = [path.join(repo, 'scratch.nosync'), path.join(assets, 'library', 'models')];
  const sb = await startWith('alma-start-blender', ALL_OFF);
  const jb = hooksOf(sb);
  check('start, a Blender film: one --settings with the guard and, the background off too, the hook on her Agent calls; the film\'s folders for the guard',
    jb.length === 1 && matchers(jb[0]) === `["Agent|Task",${G}]` && sb.env.HARNESS_BLENDER_ROOTS === JSON.stringify([path.join(film, 'blender'), path.join(film, 'cast', '*', 'model'), ...shared]), { jb, roots: sb.env.HARNESS_BLENDER_ROOTS });
  const sl = await startWith('library', ALL_OFF);
  check('start, the library thread: the same two hooks, and the library\'s folders for the guard',
    matchers(hooksOf(sl)[0] ?? { hooks: {} }) === `["Agent|Task",${G}]` && sl.env.HARNESS_BLENDER_ROOTS === JSON.stringify(shared), sl.env.HARNESS_BLENDER_ROOTS);
  const so = await startWith('alma-start-blender', { ...ALL_OFF, HARNESS_BLENDER_GUARD: 'off' });
  check('start, the same Blender film with HARNESS_BLENDER_GUARD=off: the hook on her Agent calls alone, no folders', matchers(hooksOf(so)[0] ?? { hooks: {} }) === '["Agent|Task"]' && noRoots(so), { argv: so.argv.filter((x) => x.length < 200), roots: so.env.HARNESS_BLENDER_ROOTS });
  delete process.env.HARNESS_BLENDER_GUARD;

  // the model of a start
  const DEFAULT = '--model fable --fallback-model opus';
  const modelFile = path.join(root, 'harness', 'alma-model.json');
  const modelEnv = (s: Start) => [s.env.HARNESS_ALMA_MODEL_FILE, s.env.HARNESS_ALMA_MODEL_FILM].join();
  check('model · a Blender film and the library thread with no choice: Fable, Opus the fallback', modelOf(sb) === DEFAULT && modelOf(sl) === DEFAULT, [modelOf(sb), modelOf(sl)]);
  check('model · …and with the guard off', modelOf(so) === DEFAULT, modelOf(so));
  check('model · …where the hook reads the choice: the file and the thread', modelEnv(sb) === `${modelFile},alma-start-blender` && modelEnv(sl) === `${modelFile},library` && modelEnv(so) === modelEnv(sb), [modelEnv(sb), modelEnv(sl)]);
  const sk = await startWith('alma-start-blender', { ...ALL_OFF, HARNESS_ALMA_PERMISSIONS: 'ask' });
  check('model · with permissions asked for: the same default, no hook on her Agent calls (its answer would allow the call)', modelOf(sk) === DEFAULT && matchers(hooksOf(sk)[0]) === `[${G}]`, matchers(hooksOf(sk)[0]));
  delete process.env.HARNESS_ALMA_PERMISSIONS;

  // the header's choice: kept in the file, told to the running CLI, and the next start's model; Default takes it back
  const { getAlma } = await import('../src/server/claude/process');
  const saved = () => JSON.parse(readFileSync(modelFile, 'utf8')) as Record<string, string>;
  const told = () => readFileSync(`${log}.control`, 'utf8').trim().split('\n').map((l) => JSON.parse(l) as { subtype: string; model?: string }).at(-1);
  const alma = getAlma('alma-start-blender');
  await alma.send('hello');
  await until(() => !alma.busy);
  const shown0 = alma.info();
  check('header · no choice: Default is Fable, and why', shown0.model === '' && shown0.defaultModel === 'fable' && shown0.defaultWhy === 'blender', shown0);
  await alma.setModel('sonnet');
  check('header · Sonnet: saved, and the running CLI told', saved()['alma-start-blender'] === 'sonnet' && told()?.subtype === 'set_model' && told()?.model === 'sonnet', told());
  await alma.setModel('');
  check('header · Default again: the entry gone, the running CLI told Fable, not its own setting', !('alma-start-blender' in saved()) && told()?.model === 'fable', told());
  await alma.setModel('sonnet');
  await alma.close(5000);
  const chosen = await startWith('alma-start-blender', ALL_OFF);
  check('header · the next start with a choice: --model sonnet, no fallback', modelOf(chosen) === '--model sonnet', modelOf(chosen));
  const { setAlmaModel } = await import('../src/server/claude/model');
  await setAlmaModel('alma-start-g', 'opus');
  const hf = await startWith('alma-start-g', ALL_OFF);
  check('header · a Higgsfield film with a choice: --model opus, no fallback, no model variables', modelOf(hf) === '--model opus' && !('HARNESS_ALMA_MODEL_FILE' in hf.env), modelOf(hf));
  const g = getAlma('alma-start-g');
  await g.send('hello');
  await until(() => !g.busy);
  await g.setModel('');
  check('header · …and Default there: the CLI told its own setting (no model), nothing said of Blender', told()?.subtype === 'set_model' && !('model' in told()!) && g.info().defaultWhy === undefined, told());
  await g.close(5000);

  // a film that moves to Blender while she runs follows at her next start, and the header says so once she has stopped
  const brief = path.join(film, 'brief.md');
  await setAlmaModel('alma-start-blender', '');
  await alma.setModel('');
  writeFileSync(brief, '# Blender Film\n\n- Video: Higgsfield\n');
  await alma.send('hello');
  await until(() => !alma.busy);
  const asHf = starts().at(-1)!;
  writeFileSync(brief, '# Blender Film\n\n- Video: Blender, style blocky\n');
  const heard: (string | undefined)[] = [];
  const off = alma.subscribe(() => undefined, (i) => { heard.push(i.defaultWhy); });
  check('a Higgsfield film: no model, and nothing said of Blender while she runs', noModel(asHf) && alma.info().defaultWhy === undefined, modelOf(asHf));
  await alma.close(5000);
  check('…its brief now says Blender: the open pages hear it once she stops', await until(() => heard.at(-1) === 'blender'), heard);
  off();
  const moved = await startWith('alma-start-blender', ALL_OFF);
  check('…and her next start is on Fable', modelOf(moved) === DEFAULT, modelOf(moved));

  // what the pickers say of Default
  const { defaultLabel, defaultWords } = await import('../src/components/lib/almaModel');
  check('label · a Blender film, the library, any other thread', defaultLabel('fable', 'film') === 'Default · Fable (Blender film)' && defaultLabel('fable', 'library') === 'Default · Fable (Blender)' && defaultLabel('opus[1m]') === 'Default · opus[1m]' && defaultLabel() === 'Default',
    [defaultLabel('fable', 'film'), defaultLabel('fable', 'library'), defaultLabel('opus[1m]'), defaultLabel()]);
  check('tooltip · a Blender film; any other thread as before', defaultWords('fable', 'film') === 'A Blender film runs on the most capable model unless you pick another.' && defaultWords('opus') === "Default is Claude Code's own setting (opus)." && defaultWords() === "Default is Claude Code's own setting.");

  // the guard-only start against another version's (git archive), byte for byte after the placeholders
  const ai = process.argv.indexOf('--against');
  if (ai >= 0) {
    const ref = process.argv[ai + 1];
    const other = path.join(root, 'against');
    mkdirSync(other, { recursive: true });
    const tar = spawnSync('/bin/sh', ['-c', `git -C '${REPO}' archive '${ref}' | tar -x -C '${other}'`], { encoding: 'utf8' });
    check(`--against ${ref}: copied`, tar.status === 0 && existsSync(path.join(other, 'src/server/claude/process.ts')), tar.stderr);
    symlinkSync(path.join(REPO, 'node_modules'), path.join(other, 'node_modules'));
    copyFileSync(__filename, path.join(other, 'scripts', 'alma-start-test.ts'));
    const mine = path.join(root, 'mine.json');
    const theirs = path.join(root, 'theirs.json');
    // the same environment for both: none of what npm put in this run's (it names this repo)
    const env0: Record<string, string | undefined> = Object.fromEntries(Object.entries(process.env).filter(([k]) => !k.startsWith('npm_') && k !== 'INIT_CWD'));
    env0.PATH = (process.env.PATH ?? '').split(':').filter((p) => !p.includes('node_modules/.bin')).join(':');
    const go = (dir: string, out: string) => spawnSync(path.join(REPO, 'node_modules', '.bin', 'tsx'), [path.join(dir, 'scripts', 'alma-start-test.ts')], { cwd: dir, env: { ...env0, ALMA_START_DUMP: out } as unknown as NodeJS.ProcessEnv, encoding: 'utf8' });
    const r1 = go(REPO, mine);
    const r2 = go(other, theirs);
    check('both dumps written', r1.status === 0 && r2.status === 0 && existsSync(mine) && existsSync(theirs), [r1.stderr.slice(-400), r2.stderr.slice(-400)]);
    // each dump ran in its own temp folder: replace that too
    const strip = (t: string) => t.replace(/\/[^"]*?alma-start-test-[A-Za-z0-9]+/g, '<root>');
    type Dump = Start & { settings: string | null };
    const dm = JSON.parse(strip(readFileSync(mine, 'utf8'))) as Dump;
    const dt = JSON.parse(strip(readFileSync(theirs, 'utf8'))) as Dump;
    // the guard is the one hook this start carries (a Higgsfield film, the other hooks off): its file holds the guard
    // alone, its log in the harness folder; taken out when <ref> is from before the guard (no --settings there)
    const only = dm.settings === null ? undefined : JSON.parse(dm.settings);
    check('this start: one --settings with the guard alone',
      settingsOf(dm).length === 1 && JSON.stringify(Object.keys(only?.hooks ?? {})) === '["PreToolUse"]' && matchers(only) === `[${G}]`
      && String(only.hooks.PreToolUse[0].hooks[0].command).includes(`/blender-code-guard-hook.py' '<root>/harness/blender-guard.log' || `), dm.settings);
    if (dt.settings === null && settingsOf(dt).length === 0) {
      dm.argv.splice(dm.argv.indexOf('--settings'), 2);
      dm.settings = null;
    }
    // the standing text is the one argument that changed on purpose: masked in both, checked above
    const mask = (j: Dump) => { const i = j.argv.indexOf('--append-system-prompt'); if (i >= 0) j.argv[i + 1] = '<the standing text>'; return JSON.stringify(j); };
    const a = mask(dm);
    const b = mask(dt);
    check(`the guard-only start (arguments and environment, the standing text aside, the guard's --settings aside) is byte for byte ${ref}'s (${a.length} bytes)`, a === b, (() => { let i = 0; while (i < a.length && a[i] === b[i]) i++; return { at: i, mine: a.slice(i - 80, i + 200), theirs: b.slice(i - 80, i + 200) }; })());
  }
}

main().then(() => {
  if (!DUMP) console.log(`\n${checks} checks ok`);
}).catch((e) => {
  console.error(e);
  process.exitCode = 1;
}).finally(() => {
  rmSync(root, { recursive: true, force: true });
  process.exit();
});
