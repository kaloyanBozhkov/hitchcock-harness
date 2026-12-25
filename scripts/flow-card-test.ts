// npm run flow-card:test
// The live flow folder setting and the flow's card (src/server/flow.ts, scripts/flow-card-hook.py,
// process.ts). In a temp folder (deleted after): which folder is live (env, setting, the default studio/flow);
// --set refuses a folder with no index note; front matter stripped and the cap; with no card the start's arguments
// and environment carry nothing new (the prompt is the standing text itself; its --settings hold the one hook that has no
// switch, the Workshop's, and any other fails here); with a card the prompt ends with it and the hook's settings and variable are passed; the hook answers a compaction input (the documented
// SessionStart shape) with the card and nothing else. Alma runs against a stand-in CLI that records its arguments;
// never a real Alma, never the real setting, never a write in a flow folder. The card is the app's own
// studio/flow/Flow v3.5 - Card.md when the app has it (proved under 6,000 characters), else a stand-in of its shape.
import { spawnSync } from 'node:child_process';
import { chmodSync, copyFileSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const root = mkdtempSync(path.join(os.tmpdir(), 'flow-card-test-'));
const repo = path.join(root, 'repo');
const flows = path.join(root, 'flows');
const bin = path.join(root, 'claude-standin.mjs');
const log = path.join(root, 'standin.log');
mkdirSync(repo, { recursive: true });
process.chdir(root);
process.env.HARNESS_FILM_REPO = repo;
process.env.HARNESS_DIR = path.join(root, 'harness');
process.env.HARNESS_CLAUDE_BIN = bin;
process.env.STANDIN_LOG = log;
delete process.env.HARNESS_FLOW_DIR;
delete process.env.HARNESS_ALMA_DRYRUN;
delete process.env.HARNESS_ALMA_ADD_DIRS;
delete process.env.HARNESS_CLAUDE_ACCOUNTS;
// the start's other hooks off (almaSettings.ts): the card alone is checked here, the combinations in alma-start:test
process.env.HARNESS_ALMA_FOREGROUND_MS = 'off';
process.env.HARNESS_ALMA_AGENTS_BACKGROUND = 'off';
process.env.HARNESS_BLENDER_GUARD = 'off';
delete process.env.HARNESS_BLENDER_ROOTS;
delete process.env.HARNESS_ALMA_PERMISSIONS;

const HOOK = path.join(__dirname, 'flow-card-hook.py');
const OWN_CARD = process.env.FLOW_CARD_V35 || path.join(__dirname, '..', 'studio', 'flow', 'Flow v3.5 - Card.md');

writeFileSync(bin, `#!/usr/bin/env node
import { appendFileSync } from 'node:fs';
import { createInterface } from 'node:readline';
const sid = 'sid-' + process.pid;
appendFileSync(process.env.STANDIN_LOG, JSON.stringify({ argv: process.argv.slice(2), card: process.env.HARNESS_FLOW_CARD ?? null, cap: process.env.HARNESS_FLOW_CARD_CAP ?? null }) + '\\n');
createInterface({ input: process.stdin }).on('line', () => {
  setTimeout(() => process.stdout.write(JSON.stringify({ type: 'result', subtype: 'success', is_error: false, duration_ms: 1, session_id: sid, total_cost_usd: 0 }) + '\\n'), 10);
});
`);
chmodSync(bin, 0o755);

let checks = 0;
function check(what: string, ok: boolean, got?: unknown): void {
  checks++;
  if (!ok) { console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got).slice(0, 400)}`}`); throw new Error(`failed: ${what}`); }
  console.log(`ok · ${what}`);
}
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
async function until(ok: () => boolean, ms = 8000): Promise<boolean> {
  const t0 = Date.now();
  while (Date.now() - t0 < ms) { if (ok()) return true; await sleep(30); }
  return ok();
}
type Start = { argv: string[]; card: string | null; cap: string | null };
const starts = (): Start[] => (existsSync(log) ? readFileSync(log, 'utf8').trim().split('\n').filter(Boolean).map((l) => JSON.parse(l)) : []);
const put = (p: string, body: string) => { mkdirSync(path.dirname(p), { recursive: true }); writeFileSync(p, body); };
const hook = (input: unknown, env: Record<string, string> = {}) => {
  const r = spawnSync(process.env.HARNESS_HOOK_PYTHON || 'python3', [HOOK], { input: typeof input === 'string' ? input : JSON.stringify(input), env: { PATH: process.env.PATH ?? "/usr/bin:/bin", ...env } as unknown as NodeJS.ProcessEnv, encoding: 'utf8' });
  return { code: r.status, out: r.stdout, err: r.stderr };
};

async function main(): Promise<void> {
  // the harness root (recipes.ts) is found from the working folder at import: from the repo, as the server does
  process.chdir(path.join(__dirname, '..'));
  await import('../src/server/recipes');
  process.chdir(root);
  const f = await import('../src/server/flow');
  const { almaAppendPrompt, getAlma } = await import('../src/server/claude/process');
  const ALMA_APPEND_PROMPT = almaAppendPrompt();

  // which folder is live
  check('env wins', f.resolveFlowDir({ HARNESS_FLOW_DIR: '/x' }, '/y').dir === '/x');
  check('then the setting', JSON.stringify(f.resolveFlowDir({}, '/y')) === JSON.stringify({ dir: '/y', from: 'setting' }));
  check('then the studio\'s own rules folder', JSON.stringify(f.resolveFlowDir({}, undefined)) === JSON.stringify({ dir: path.join(repo, 'flow'), from: 'default' }));
  check('version of a folder by its name', f.flowVersionOf('/a/Film Flow v3.5 (draft, not live)') === '3.5' && f.noteInFlow('/a/Film Flow v3.5 (x)', '12 Release') === '/a/Film Flow v3.5 (x)/Flow v3.5 - 12 Release.md');

  // the setting and --set
  const v34 = path.join(flows, 'v34');
  const v35 = path.join(repo, 'flow');
  put(path.join(v34, 'Film Flow v3.3.md'), '# index\n');
  put(path.join(v34, 'Flow v3.3 - 0 Standing rules.md'), 'rules\n');
  put(path.join(v35, 'Film Flow v3.5.md'), '# index\n');
  // the app's own v3.5 card, copied (read only) when the app has it, else a stand-in of the same shape
  let realCard = false;
  try { copyFileSync(OWN_CARD, path.join(v35, 'Flow v3.5 - Card.md')); realCard = true; } catch {
    put(path.join(v35, 'Flow v3.5 - Card.md'), '---\ntags: [x]\nstatus: draft\n---\n# Flow v3.5 · Card\n\nTen rules.\n\n1. **You are the orchestrator.**\n');
  }
  mkdirSync(path.join(flows, 'no-index'), { recursive: true });
  check('no setting yet: studio/flow, v3.5 by its index note', f.flowDirSync().dir === v35 && f.flowDirSync().from === 'default' && f.liveFlowSync().version === '3.5');
  const refused = f.setFlowSetting(path.join(flows, 'no-index'));
  check('--set refuses a folder with no index note, writes nothing', !refused.ok && !existsSync(f.flowSettingFile()), refused);
  check('--set refuses a folder that is not there', !f.setFlowSetting(path.join(flows, 'nope')).ok);
  const cli = (args: string[]) => spawnSync(path.join(__dirname, '..', 'node_modules', '.bin', 'tsx'), [path.join(__dirname, 'flow.ts'), ...args], { env: process.env, encoding: 'utf8' });
  const set = cli(['--set', v35]);
  check('npm run flow -- --set <v3.5 copy>: done', set.status === 0 && JSON.parse(readFileSync(f.flowSettingFile(), 'utf8')).folder === v35, set.stdout + set.stderr);
  const shown = cli(['--show']);
  check('--show names the folder, the setting and the card', shown.status === 0 && shown.stdout.includes(v35) && /from: the setting/.test(shown.stdout) && /card: Flow v3\.5 - Card\.md/.test(shown.stdout), shown.stdout);
  check('the server resolves the same', (await f.flowDir()).dir === v35);
  process.env.HARNESS_FLOW_DIR = v34;
  check('HARNESS_FLOW_DIR overrides the setting', (await f.flowDir()).dir === v34 && (await f.flowDir()).from === 'env');
  delete process.env.HARNESS_FLOW_DIR;

  // the card's text
  check('front matter stripped', f.stripFrontMatter('---\na: 1\nb: [x]\n---\n# Card\n\ntext\n') === '# Card\n\ntext');
  check('no front matter: the text as it is (trimmed)', f.stripFrontMatter('# Card\n---\nx\n') === '# Card\n---\nx');
  check('an unclosed front matter is kept', f.stripFrontMatter('---\na: 1\n# Card') === '---\na: 1\n# Card');
  const long = 'x'.repeat(7000);
  check('over the cap: the first 6,000 and cut', f.cardText(`---\na: 1\n---\n${long}`).text.length === 6000 && f.cardText(long).cut);
  check('under the cap: whole', !f.cardText('abc').cut && f.cardText('abc').text === 'abc');
  check('the card note: the one ending in "- Card.md"', f.cardNoteIn(['Film Flow v3.5.md', 'Flow v3.5 - Card.md', 'Flow v3.5 - Task - X.md']) === 'Flow v3.5 - Card.md' && f.cardNoteIn(['Flow v3.3 - 0 Standing rules.md']) === undefined);
  const card = await f.readCard();
  const cardMd = readFileSync(path.join(v35, 'Flow v3.5 - Card.md'), 'utf8');
  if (realCard) check('the app\'s own v3.5 card is under 6,000 characters (given whole)', !f.cardText(cardMd).cut && f.stripFrontMatter(cardMd).length < 6000, f.stripFrontMatter(cardMd).length);
  check(`readCard: the v3.5 card (${realCard ? 'the app\'s own' : 'a stand-in'}), front matter gone`, !!card && card.file === path.join(v35, 'Flow v3.5 - Card.md') && card.text === f.stripFrontMatter(cardMd) && !card.text.startsWith('---') && card.text.startsWith('#'));

  process.env.HARNESS_FLOW_DIR = path.join(root, 'not-there');
  check('a flow folder that cannot be read: no card, no throw', (await f.readCard()) === undefined);
  delete process.env.HARNESS_FLOW_DIR;

  // a start with no card (v3.3): nothing new
  f.setFlowSetting(v34);
  check('readCard in v3.3: none', (await f.readCard()) === undefined);
  const a = getAlma('flow-a');
  await a.send('one');
  await until(() => !a.busy && starts().length === 1);
  const s0 = starts()[0];
  const p0 = s0.argv[s0.argv.indexOf('--append-system-prompt') + 1];
  check('no card: the prompt is the standing text byte for byte', p0 === ALMA_APPEND_PROMPT);
  // the one hook with no switch, the tripwire around the Workshop's approvals (almaSettings.ts; its own rules: alma-start-test), and no other
  const settingsOf = (s: Start) => s.argv.flatMap((x, i) => (x === '--settings' ? [JSON.parse(readFileSync(s.argv[i + 1], 'utf8')) as { hooks: Record<string, unknown[]> }] : []));
  const { almaSettings } = await import('../src/server/claude/almaSettings');
  const tripwire = (almaSettings({ cap: false, agents: false, card: false, blender: false, workshop: 'light' }) as { hooks: { PreToolUse: unknown[] } }).hooks.PreToolUse;
  check('no card: --settings holds the Workshop\'s hook alone, no card variable', tripwire.length === 1 && JSON.stringify(settingsOf(s0)) === JSON.stringify([{ hooks: { PreToolUse: tripwire } }]) && s0.card === null && s0.cap === null, { settings: settingsOf(s0), card: s0.card, cap: s0.cap });
  await a.close(5000);

  // a start with the card (v3.5 copy)
  f.setFlowSetting(v35);
  const b = getAlma('flow-b');
  await b.send('one');
  await until(() => !b.busy && starts().length === 2);
  const s1 = starts()[1];
  const p1 = s1.argv[s1.argv.indexOf('--append-system-prompt') + 1];
  check('card: the prompt is the standing text, then the card block', p1 === `${ALMA_APPEND_PROMPT}\n\n${f.cardBlock(card!.file, card!.text)}` && p1.endsWith(card!.text));
  const [settings, ...more] = settingsOf(s1);
  const onStart = settings?.hooks.SessionStart as { matcher: string; hooks: { command: string; timeout: number }[] }[] | undefined;
  check('card: --settings adds one SessionStart hook on "compact", the hook script, a 10 s timeout, and nothing else',
    !more.length && Object.keys(settings?.hooks ?? {}).join() === 'PreToolUse,SessionStart' && JSON.stringify(settings.hooks.PreToolUse) === JSON.stringify(tripwire)
    && onStart?.length === 1 && onStart[0].matcher === 'compact' && onStart[0].hooks.length === 1 && onStart[0].hooks[0].command.endsWith(` '${HOOK}'`) && existsSync(HOOK) && onStart[0].hooks[0].timeout === 10, settings);
  check('card: the hook variable names the card file, cap 6000', s1.card === card!.file && s1.cap === '6000', s1);
  const rest = (s: Start) => { const v = [...s.argv]; v.splice(v.indexOf('--append-system-prompt'), 2); const i = v.indexOf('--settings'); if (i >= 0) v.splice(i, 2); return v.map((x) => x.replace(/flow-[ab]/, 'F')); };
  check('card: every other argument as with no card', JSON.stringify(rest(s0)) === JSON.stringify(rest(s1)), [rest(s0), rest(s1)]);
  await b.close(5000);

  // the hook, with the documented SessionStart input
  const base = { session_id: 'abc', transcript_path: '/t.jsonl', cwd: repo, hook_event_name: 'SessionStart', model: 'claude-x' };
  const env = { HARNESS_FLOW_CARD: card!.file, HARNESS_FLOW_CARD_CAP: '6000' };
  const h = hook({ ...base, source: 'compact' }, env);
  const out = h.out ? JSON.parse(h.out) : undefined;
  check('hook, source "compact": JSON with hookSpecificOutput.additionalContext = the card, front matter gone, exit 0',
    h.code === 0 && out?.hookSpecificOutput?.hookEventName === 'SessionStart' && out.hookSpecificOutput.additionalContext.endsWith(card!.text) && !out.hookSpecificOutput.additionalContext.includes('tags:'), h);
  check('hook: under the 10,000-character cap Claude Code keeps whole', out.hookSpecificOutput.additionalContext.length < 10000);
  for (const source of ['startup', 'resume', 'clear']) check(`hook, source "${source}": prints nothing`, hook({ ...base, source }, env).out === '');
  check('hook without the variable: nothing', hook({ ...base, source: 'compact' }).out === '');
  check('hook, a missing card file: nothing, exit 0', (() => { const r = hook({ ...base, source: 'compact' }, { HARNESS_FLOW_CARD: path.join(root, 'gone.md') }); return r.out === '' && r.code === 0; })());
  check('hook, bad input: nothing, exit 0', (() => { const r = hook('not json', env); return r.out === '' && r.code === 0; })());
  const big = path.join(root, 'big - Card.md');
  writeFileSync(big, `---\na: 1\n---\n${'y'.repeat(7000)}`);
  const hb = JSON.parse(hook({ ...base, source: 'compact' }, { HARNESS_FLOW_CARD: big, HARNESS_FLOW_CARD_CAP: '6000' }).out);
  check('hook, a card over the cap: the first 6,000 only', hb.hookSpecificOutput.additionalContext.endsWith('y'.repeat(6000)) && !hb.hookSpecificOutput.additionalContext.includes('y'.repeat(6001)));
  writeFileSync(card!.file, `${cardMd}\nEleven rules.\n`);
  check('hook reads the card fresh (a changed card reaches the next compaction)', JSON.parse(hook({ ...base, source: 'compact' }, env).out).hookSpecificOutput.additionalContext.includes('Eleven rules'));
}

main().then(() => {
  console.log(`\n${checks} checks ok`);
}).catch((e) => {
  console.error(e);
  process.exitCode = 1;
}).finally(() => {
  rmSync(root, { recursive: true, force: true });
  process.exit();
});
