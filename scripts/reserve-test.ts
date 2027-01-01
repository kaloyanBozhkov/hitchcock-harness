// npm run reserve:test
// The reserve switch (src/server/claude/reserve.ts, limit.ts, process.ts). In a temp folder
// (deleted after) with a stand-in for the claude CLI that records, per process, only whether an API key reached it:
// the setting file round trip; turning on without a key is refused; Alma's environment carries ANTHROPIC_API_KEY
// only when on with a key and never HARNESS_RESERVE_API_KEY; the spend adds up by month; the limit words; and a
// flip applied to a live Alma (closed at once when idle, at the end of the turn when busy, resumed on the same
// session). Never touches a real Alma, a real key or a real film. Key values are never printed.
import { chmodSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const root = mkdtempSync(path.join(os.tmpdir(), 'reserve-test-'));
const repo = path.join(root, 'repo');
const bin = path.join(root, 'claude-standin.mjs');
const log = path.join(root, 'standin.log');
mkdirSync(repo, { recursive: true });
process.env.HARNESS_ROOT_FOR_TEST = process.cwd();
process.chdir(root); // .env.local is read from the working folder: this one, not the harness's
process.env.HARNESS_FILM_REPO = repo;
process.env.HARNESS_DIR = path.join(root, 'harness');
process.env.HARNESS_CLAUDE_BIN = bin;
process.env.STANDIN_LOG = log;
const linesLog = path.join(root, 'standin-lines.log');
process.env.STANDIN_LINES = linesLog;
for (const k of ['HARNESS_ALMA_AGENTS_BACKGROUND', 'HARNESS_ALMA_FOREGROUND_MS', 'HARNESS_ALMA_FOREGROUND_HOW', 'HARNESS_ALMA_PERMISSIONS', 'BASH_DEFAULT_TIMEOUT_MS', 'BASH_MAX_TIMEOUT_MS']) delete process.env[k];
delete process.env.HARNESS_ALMA_DRYRUN;
delete process.env.HARNESS_ALMA_ADD_DIRS;
delete process.env.HARNESS_RESERVE_API_KEY;
const FAKE = 'sk-ant-api03-test-only';

writeFileSync(bin, `#!/usr/bin/env node
import { appendFileSync, existsSync, readFileSync } from 'node:fs';
import { createInterface } from 'node:readline';
const sid = process.argv.includes('--resume') ? process.argv[process.argv.indexOf('--resume') + 1] : 'sid-' + process.pid;
const onKey = !!process.env.ANTHROPIC_API_KEY;
// each process counts from 0 (as a CLI that does not carry the session's cost over would); the nth process adds n a turn
const step = (existsSync(process.env.STANDIN_LOG) ? readFileSync(process.env.STANDIN_LOG, 'utf8').trim().split('\\n').filter(Boolean).length : 0) + 1;
let total = 0;
const arg = (k) => (process.argv.includes(k) ? process.argv[process.argv.indexOf(k) + 1] : undefined);
appendFileSync(process.env.STANDIN_LOG, JSON.stringify({ pid: process.pid, onKey, passedReserveName: 'HARNESS_RESERVE_API_KEY' in process.env, resumed: process.argv.includes('--resume'), sid,
  settings: arg('--settings'), cap: process.env.HARNESS_FOREGROUND_CAP_MS, bashDefault: process.env.BASH_DEFAULT_TIMEOUT_MS, bashMax: process.env.BASH_MAX_TIMEOUT_MS }) + '\\n');
createInterface({ input: process.stdin }).on('line', (l) => {
  appendFileSync(process.env.STANDIN_LINES, JSON.stringify({ at: Date.now(), text: JSON.parse(l).message?.content?.[0]?.text ?? '' }) + '\\n');
  total += step;
  const t = total;
  setTimeout(() => process.stdout.write(JSON.stringify({ type: 'result', subtype: 'success', is_error: false, duration_ms: 1, session_id: sid, total_cost_usd: t }) + '\\n'), l.includes('slow') ? 800 : 10);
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
const sentLines = (): { at: number; text: string }[] => (existsSync(linesLog) ? readFileSync(linesLog, 'utf8').trim().split('\n').filter(Boolean).map((l) => JSON.parse(l)) : []);
const starts = (): { pid: number; onKey: boolean; passedReserveName: boolean; resumed: boolean; sid: string; settings?: string; cap?: string; bashDefault?: string; bashMax?: string }[] =>
  existsSync(log) ? readFileSync(log, 'utf8').trim().split('\n').filter(Boolean).map((l) => JSON.parse(l)) : [];

async function main(): Promise<void> {
  const r = await import('../src/server/claude/reserve');
  const { isUsageLimitText } = await import('../src/server/claude/limit');
  const { getAlma, reserveChanged, stopOwnAlmas } = await import('../src/server/claude/process');
  const settingFile = path.join(process.env.HARNESS_DIR!, 'alma-reserve.json');

  // the setting and the key
  check('off by default, no file', !r.readReserve().on && !existsSync(settingFile));
  check('no key saved', !r.hasReserveKey());
  const refused = await r.setReserveOn(true);
  check('turning on without a key is refused with 409 and the words', !refused.ok && refused.status === 409 && refused.error === r.NO_KEY_WORDS, refused);
  check('the refusal wrote nothing', !existsSync(settingFile));
  writeFileSync(path.join(root, '.env.local'), `OTHER=1\nHARNESS_RESERVE_API_KEY="${FAKE}"\n`);
  check('a key added to .env.local is seen without a restart', r.hasReserveKey() && r.readReserveKey() === FAKE);
  const on = await r.setReserveOn(true);
  check('turning on with a key', on.ok && on.view.on && on.view.hasKey && !!on.view.since);
  const saved = JSON.parse(readFileSync(settingFile, 'utf8')) as { on: boolean; since: string; spent: object };
  check('the file holds on, since and spent, never the key', saved.on === true && typeof saved.since === 'string' && typeof saved.spent === 'object' && !readFileSync(settingFile, 'utf8').includes(FAKE));
  check('the view says hasKey and nothing of the key', !JSON.stringify(r.reserveView()).includes(FAKE));
  check('round trip: read back on', r.readReserve().on);
  const off = await r.setReserveOn(false);
  check('turning off', off.ok && !off.view.on && !r.readReserve().on);

  // Alma's environment
  const base = { PATH: '/bin', ANTHROPIC_API_KEY: 'parent-key', ANTHROPIC_AUTH_TOKEN: 't', HARNESS_RESERVE_API_KEY: FAKE, CLAUDECODE: '1', CLAUDE_CODE_ENTRYPOINT: 'x', CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS: '5' } as unknown as NodeJS.ProcessEnv;
  const plan = r.almaEnv(base);
  check('off: no ANTHROPIC_API_KEY, no token, no reserve name, no parent session variables',
    !('ANTHROPIC_API_KEY' in plan) && !('ANTHROPIC_AUTH_TOKEN' in plan) && !('HARNESS_RESERVE_API_KEY' in plan) && !('CLAUDECODE' in plan) && !('CLAUDE_CODE_ENTRYPOINT' in plan) && plan.CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS === '5' && plan.PATH === '/bin');
  const keyed = r.almaEnv(base, FAKE);
  check('on: ANTHROPIC_API_KEY is the reserve key, the reserve name still not passed', keyed.ANTHROPIC_API_KEY === FAKE && !('HARNESS_RESERVE_API_KEY' in keyed) && !('ANTHROPIC_AUTH_TOKEN' in keyed));
  const kept = r.almaEnv({ ...base, HARNESS_TUNNEL_TOKEN: 'tok', CLAUDE_CODE_SUBPROCESS_ENV_SCRUB: '1', CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC: '1' } as unknown as NodeJS.ProcessEnv, FAKE);
  check('no remote-access token; the person\'s own opt-outs kept', !('HARNESS_TUNNEL_TOKEN' in kept) && kept.CLAUDE_CODE_SUBPROCESS_ENV_SCRUB === '1' && kept.CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC === '1' && !('CLAUDE_CODE_ENTRYPOINT' in kept));
  check('a start reads the setting: off gives no key', r.reserveKeyForStart() === undefined);

  // the foreground cap (foreground.ts): her own foreground commands move to the background after a minute
  {
    const f = await import('../src/server/claude/foreground');
    check('cap · one minute by default', f.foregroundCapMs({}) === 60_000 && f.FOREGROUND_CAP_MS === 60_000);
    check('cap · the setting overrides it, never under 10 s; off and 0 switch it off; nonsense is the default',
      f.foregroundCapMs({ HARNESS_ALMA_FOREGROUND_MS: '90000' }) === 90_000 && f.foregroundCapMs({ HARNESS_ALMA_FOREGROUND_MS: '500' }) === 10_000
      && f.foregroundCapMs({ HARNESS_ALMA_FOREGROUND_MS: 'off' }) === undefined && f.foregroundCapMs({ HARNESS_ALMA_FOREGROUND_MS: '0' }) === undefined && f.foregroundCapMs({ HARNESS_ALMA_FOREGROUND_MS: 'x' }) === 60_000);
    check('cap · the hook way by default; env with permissions asked for, or by the setting',
      f.capHow({}) === 'hook' && f.capHow({ HARNESS_ALMA_PERMISSIONS: 'ask' }) === 'env' && f.capHow({ HARNESS_ALMA_FOREGROUND_HOW: 'env' }) === 'env');
    const hooked = f.withForegroundCap({ PATH: '/bin', BASH_DEFAULT_TIMEOUT_MS: '5' } as Record<string, string | undefined>, 60_000, 'hook');
    check('cap · hook: the hook\'s variable set, the Bash timeouts of the server left as they were (sub-agents keep the CLI\'s own)', hooked.HARNESS_FOREGROUND_CAP_MS === '60000' && hooked.BASH_DEFAULT_TIMEOUT_MS === '5' && !('BASH_MAX_TIMEOUT_MS' in hooked));
    const envd = f.withForegroundCap({ PATH: '/bin', BASH_DEFAULT_TIMEOUT_MS: '600000', HARNESS_FOREGROUND_CAP_MS: '1' } as Record<string, string | undefined>, 60_000, 'env');
    check('cap · env: both Bash timeouts at the cap, whatever the server had; no hook variable', envd.BASH_DEFAULT_TIMEOUT_MS === '60000' && envd.BASH_MAX_TIMEOUT_MS === '60000' && !('HARNESS_FOREGROUND_CAP_MS' in envd));
    check('cap · off: nothing set', !('HARNESS_FOREGROUND_CAP_MS' in f.withForegroundCap({}, undefined, 'hook')) && !('BASH_MAX_TIMEOUT_MS' in f.withForegroundCap({}, undefined, 'env')));
    const hdir = path.join(root, 'hookdir');
    const st = await import('../src/server/claude/almaSettings');
    const args = st.almaSettingsArgs(hdir, { cap: true, agents: false, card: false, blender: false, workshop: false });
    const hs = args.length === 2 ? JSON.parse(readFileSync(args[1], 'utf8')) : undefined;
    check('cap · hook: --settings names a file with one PreToolUse hook on Bash running the hook script', args[0] === '--settings' && hs?.hooks?.PreToolUse?.[0]?.matcher === 'Bash' && /foreground-cap-hook\.py'$/.test(hs.hooks.PreToolUse[0].hooks[0].command), hs);
    check('cap · env or off (nothing else on) pass no settings', st.almaSettingsArgs(hdir, { cap: false, agents: false, card: false, blender: false, workshop: false }).length === 0);
    // the hook script itself, as the CLI runs it
    const { spawnSync } = await import('node:child_process');
    const hook = (input: object, cap = '60000'): string => spawnSync('/usr/bin/python3', [path.join(process.env.HARNESS_ROOT_FOR_TEST!, 'scripts', 'foreground-cap-hook.py')], { input: JSON.stringify(input), env: { PATH: '/usr/bin:/bin', HARNESS_FOREGROUND_CAP_MS: cap } as unknown as NodeJS.ProcessEnv }).stdout.toString();
    const out = (o: string) => (o ? JSON.parse(o).hookSpecificOutput : undefined);
    const lowered = out(hook({ tool_name: 'Bash', tool_input: { command: 'render', description: 'd', timeout: 600000 } }));
    check('hook · her foreground call with a 10-minute timeout gets the cap, the rest of its input kept', lowered?.permissionDecision === 'allow' && lowered.updatedInput.timeout === 60000 && lowered.updatedInput.command === 'render' && lowered.updatedInput.description === 'd', lowered);
    check('hook · a call with no timeout gets the cap', out(hook({ tool_name: 'Bash', tool_input: { command: 'x' } }))?.updatedInput?.timeout === 60000);
    check('hook · a call under the cap is left alone', hook({ tool_name: 'Bash', tool_input: { command: 'x', timeout: 30000 } }) === '');
    check('hook · a sub-agent\'s call is left alone', hook({ tool_name: 'Bash', agent_id: 'a1', tool_input: { command: 'x', timeout: 600000 } }) === '');
    check('hook · a call already in the background is left alone', hook({ tool_name: 'Bash', tool_input: { command: 'x', run_in_background: true, timeout: 600000 } }) === '');
    check('hook · no cap or bad input: no change, never a refusal', hook({ tool_name: 'Bash', tool_input: { command: 'x' } }, '') === '' && spawnSync('/usr/bin/python3', [path.join(process.env.HARNESS_ROOT_FOR_TEST!, 'scripts', 'foreground-cap-hook.py')], { input: 'not json', env: { HARNESS_FOREGROUND_CAP_MS: '60000' } as unknown as NodeJS.ProcessEnv }).stdout.toString() === '');
  }

  // spend by month
  await r.addReserveSpend(1.25, new Date(2026, 10, 3));
  await r.addReserveSpend(0.5, new Date(2026, 10, 20));
  await r.addReserveSpend(2, new Date(2026, 11, 1));
  await r.addReserveSpend(-1, new Date(2026, 10, 20));
  const spent = r.readReserve().spent;
  check('the spend adds up by month', spent['2026-11'] === 1.75 && spent['2026-12'] === 2 && Object.keys(spent).length === 2, spent);
  const thisMonth = spent[r.monthOf()] ?? 0;               // (0 in every month but the two above)

  // the limit words
  for (const t of ["You've hit your weekly limit · resets 3pm (Europe/London)", "You've hit your session limit", 'Claude AI usage limit reached|1763380800', "you've hit your Opus limit", "You've hit your usage limit"]) check(`limit words: ${t}`, isUsageLimitText(t));
  for (const t of ['The render hit the time limit', 'weekly limit of 3 takes']) check(`not limit words: ${t}`, !isUsageLimitText(t));

  // a flip applied to a live Alma
  const alma = getAlma('reserve-film');
  await alma.send('one');
  await until(() => !alma.busy && starts().length === 1);
  const first = starts()[0];
  check('off: the first process starts on the plan, without the reserve name', !!first && !first.onKey && !first.passedReserveName);
  check('the thread says plan', alma.info().reserve?.on === false && alma.info().reserve?.onKey === false && alma.info().reserve?.hasKey === true);
  await r.setReserveOn(true);
  reserveChanged();
  check('idle: the plan process is closed at once', await until(() => !alma.alive));
  check('with no process the thread reads as on the key', alma.info().reserve?.onKey === true);
  await alma.send('two');
  await until(() => !alma.busy && starts().length === 2);
  const second = starts()[1];
  check('the next message resumes the same session on the key', !!second && second.onKey && second.resumed && second.sid === first.sid && !second.passedReserveName, second);
  check('the turn on the key is counted for this month', await until(() => (r.readReserve().spent[r.monthOf()] ?? 0) > thisMonth), r.readReserve().spent);
  const before = r.readReserve().spent[r.monthOf()];

  // busy: the flip waits for the end of the turn
  void alma.send('slow three');
  await sleep(150);
  await r.setReserveOn(false);
  reserveChanged();
  check('busy: the process stays while the turn runs', alma.alive && alma.busy);
  check('busy: the thread shows the change as pending (on is off, the process is still on the key)', alma.info().reserve?.on === false && alma.info().reserve?.onKey === true);
  check('busy: closed once the turn ended', await until(() => !alma.alive));
  check('the busy turn on the key was counted too', (r.readReserve().spent[r.monthOf()] ?? 0) > before);
  const afterOff = r.readReserve().spent[r.monthOf()];
  await alma.send('four');
  await until(() => !alma.busy && starts().length === 3);
  const third = starts()[2];
  check('back on the plan, same session', !!third && !third.onKey && third.resumed && third.sid === first.sid, third);
  check('a plan turn is not counted', r.readReserve().spent[r.monthOf()] === afterOff);
  check('the thread info never holds the key', !JSON.stringify(alma.info()).includes(FAKE));
  check('cap · every start got the hook\'s settings and variable, and no Bash timeouts of its own', starts().every((x) => !!x.settings && x.cap === '60000' && !x.bashDefault && !x.bashMax), starts());

  // tellNow (a render she asked for is over, render-note.ts): a message of its own; it wakes her when idle and waits
  // behind her turn when she is in one, never interrupting it
  {
    const at0 = sentLines().length;
    alma.tellNow('Render done · v12 master · cut/renders/v12-master.mp4', 'NOTE-idle-41: the master is done');
    check('tellNow · idle: the note goes to her at once, as a <harness-note>', await until(() => sentLines().slice(at0).some((l) => l.text.startsWith('<harness-note>NOTE-idle-41'))), sentLines().slice(at0));
    check('tellNow · the thread shows the line', alma.liveEvents().some((e) => e.kind === 'system' && e.text === 'Render done · v12 master · cut/renders/v12-master.mp4'));
    await until(() => !alma.busy);
    const at1 = sentLines().length;
    void alma.send('slow six');
    await until(() => sentLines().length > at1);
    alma.tellNow('Render failed · v13 480p · ffmpeg failed:', 'NOTE-busy-42: the 480p failed');
    await sleep(300);
    check('tellNow · busy: nothing written while her turn runs', !sentLines().slice(at1).some((l) => l.text.includes('NOTE-busy-42')));
    check('tellNow · busy: written once the turn ended, once', await until(() => sentLines().slice(at1).filter((l) => l.text.includes('NOTE-busy-42')).length === 1) && (await sleep(300), sentLines().slice(at1).filter((l) => l.text.includes('NOTE-busy-42')).length === 1));
    const slow = sentLines().slice(at1).find((l) => l.text.includes('slow six'))!;
    const busyNote = sentLines().slice(at1).find((l) => l.text.includes('NOTE-busy-42'))!;
    check('tellNow · after the slow turn\'s result (800 ms), not before', busyNote.at - slow.at >= 750, busyNote.at - slow.at);
    await until(() => !alma.busy);
  }
  stopOwnAlmas();
  console.log(`\n${checks} checks passed`);
}

main()
  .catch((e: unknown) => { console.error(e instanceof Error ? e.message : String(e)); process.exitCode = 1; })
  .finally(() => {
    try { (globalThis as unknown as { __almaSessions?: Map<string, { stopNow(): void }> }).__almaSessions?.forEach((a) => a.stopNow()); } catch { /* none */ }
    setTimeout(() => { rmSync(root, { recursive: true, force: true }); process.exit(process.exitCode ?? 0); }, 300);
  });
