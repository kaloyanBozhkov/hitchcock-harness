// npx tsx scripts/message-at-test.ts
// Whether a message reached Alma (sendAndSee in src/server/claude/thread.ts, messageAt in process.ts), with a stand-in for the
// claude CLI (scripts/fixtures/fake-claude.mjs): at once when she is idle, once her turn before it is over when she is busy; and
// not, when the user interrupts her while it waits or when she cannot start. The record page writes "told" by it (send.ts).
// Nothing is spent. The temp folder is deleted after.
import { chmodSync, existsSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const root = realpathSync(mkdtempSync(path.join(os.tmpdir(), 'message-at-test-')));
const log = path.join(root, 'fake.jsonl');
const fake = path.resolve('scripts/fixtures/fake-claude.mjs');
for (const film of ['a', 'b']) { mkdirSync(path.join(root, 'assets/films', film), { recursive: true }); writeFileSync(path.join(root, 'assets/films', film, 'brief.md'), `# ${film}\n`); }
mkdirSync(path.join(root, 'acct'));
Object.assign(process.env, {
  HARNESS_FILM_REPO: root, HARNESS_DRIVE_ROOT: path.join(root, 'assets'), HARNESS_LIBRARY: path.join(root, 'assets/library'), HARNESS_DIR: path.join(root, 'harness'),
  HARNESS_CLAUDE_BIN: fake, HARNESS_CLAUDE_CWD: root, CLAUDE_CONFIG_DIR: path.join(root, 'acct'), FAKE_LOG: log, HARNESS_NO_CUT_WATCH: '1',
});
for (const k of ['HARNESS_ALMA_DRYRUN', 'HARNESS_KEEPER', 'HARNESS_CLAUDE_ACCOUNTS', 'MOCK']) delete process.env[k];
chmodSync(fake, 0o755);

let checks = 0;
function check(what: string, ok: boolean, got?: unknown): void {
  checks++;
  if (!ok) { console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got).slice(0, 900)}`}`); throw new Error(`failed: ${what}`); }
  console.log(`ok · ${what}`);
}
const has = (text: string) => existsSync(log) && readFileSync(log, 'utf8').includes(text);

async function main(): Promise<void> {
  const { sendAndSee, sendToAlma } = await import('../src/server/claude/thread');
  const { alma } = await import('../src/server/claude/almas');
  // the wait for an answer is no reason to stay: the test keeps the process open
  const open = setInterval(() => undefined, 1000);
  check('idle: it goes to her', (await sendAndSee('a', 'one')) && has('one'));
  await sendToAlma('a', 'busy #steps:6:300');
  let over = false;
  const later = sendAndSee('a', 'two').then((x) => { over = true; return x; });
  await new Promise((done) => setTimeout(done, 700));
  check('busy: it waits, and is not said to be with her', !over && !has('"two'), readFileSync(log, 'utf8').slice(-300));
  check('…and goes to her after her turn', (await later) && has('two'));
  await sendToAlma('a', 'busy again #steps:20:300');
  const lost = sendAndSee('a', 'three');
  await new Promise((done) => setTimeout(done, 300));
  await alma('a').interrupt();
  check('interrupted while it waits: it did not reach her', !(await lost) && !has('three'));
  check('a message nobody knows of: not said to be with her', (await alma('a').messageAt('nobody')) === undefined);
  process.env.HARNESS_CLAUDE_BIN = path.join(root, 'no-such-claude');
  const errors = () => alma('b').liveEvents().filter((e) => e.kind === 'error').length;
  const wrong = errors();
  check('there is no claude to start: it did not reach her, said in one line', !(await sendAndSee('b', 'four')) && !has('four') && errors() === wrong + 1, alma('b').liveEvents().filter((e) => e.kind === 'error'));
  const dies = path.join(root, 'dies');
  writeFileSync(dies, '#!/bin/sh\nsleep 0.3; echo "not logged in" >&2; exit 1\n');
  chmodSync(dies, 0o755);
  process.env.HARNESS_CLAUDE_BIN = dies;
  check('it starts and ends without a word: it did not reach her', !(await sendAndSee('b', 'five')));
  /** A claude that reads one line, says these, and ends. */
  const says = (...lines: object[]) => {
    const file = path.join(root, `says-${Math.random().toString(36).slice(2)}`);
    writeFileSync(file, `#!/usr/bin/env node\nprocess.stdin.once('data', () => { for (const l of ${JSON.stringify(lines)}) console.log(JSON.stringify({ session_id: 's', uuid: String(Math.random()), ...l })); setTimeout(() => process.exit(1), 200); });\n`);
    chmodSync(file, 0o755);
    process.env.HARNESS_CLAUDE_BIN = file;
  };
  const init = { type: 'system', subtype: 'init', mcp_servers: [] };
  const words = (text: string, more: object = {}, model = 'claude') => ({ type: 'assistant', parent_tool_use_id: null, message: { id: 'm', role: 'assistant', model, content: [{ type: 'text', text }] }, ...more });
  const result = (ok: boolean) => ({ type: 'result', subtype: ok ? 'success' : 'error_during_execution', is_error: !ok, result: 'x' });
  for (const [what, lines, had] of [
    ['logged out, said by the program in her place', [init, words('Not logged in · Please run /login', { error: 'authentication_failed' }, '<synthetic>'), result(false)], false],
    ['logged out, a result alone', [init, result(false)], false],
    ['its start, and a late line of a sub-agent from the turn before', [init, { type: 'system', subtype: 'task_notification', task_id: 't', status: 'completed' }, { ...words('step'), parent_tool_use_id: 'toolu_1' }], false],
    ['her words, and then it fails', [init, words('Looking at the lines'), result(false)], true],
    ['her first letters', [init, { type: 'stream_event', parent_tool_use_id: null, event: { type: 'content_block_delta', index: 0, delta: { type: 'text_delta', text: 'L' } } }], true],
    ['a turn that ended well without a word', [init, result(true)], true],
  ] as [string, object[], boolean][]) {
    says(...lines);
    check(`${what}: ${had ? 'she has it' : 'it did not reach her'}`, (await sendAndSee('b', what)) === had);
  }
  clearInterval(open);
  console.log(`\n${checks} checks passed`);
}

main().then(() => { rmSync(root, { recursive: true, force: true }); process.exit(0); }, (e: unknown) => { rmSync(root, { recursive: true, force: true }); console.error(e); process.exit(1); });
