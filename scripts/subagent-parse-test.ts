// npx tsx scripts/subagent-parse-test.ts
// Sub-agent files are parsed once per file (src/server/claude/tasks.ts): the first read of a thread
// parsed every sub-agent's file whole (1.4 to 2 s of processor), again after its transcript was let go, and a running
// one's whole file on every read. Checks, in a temp folder (deleted after):
// - the steps come out as before: tool calls, a failed result, a jobs_wait counted against the batch, a big image result
//   that changes nothing (searched in the bytes, never parsed)
// - a second tracker (another reader, or the history read again after it was let go) takes the kept parse: the file's
//   bytes are not read again while its size and mtime stay
// - a growing (running) file is read on from where it stopped: the old part is not parsed again
import { appendFileSync, mkdirSync, mkdtempSync, rmSync, statSync, utimesSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { subagentsDir } from '../src/server/claude/accounts';
import { subagentParseCache, TaskTracker } from '../src/server/claude/tasks';

const root = mkdtempSync(path.join(os.tmpdir(), 'subagent-parse-test-'));
let checks = 0;
function check(what: string, ok: boolean, got?: unknown): void {
  checks++;
  if (!ok) { console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got).slice(0, 600)}`}`); throw new Error(`failed: ${what}`); }
  console.log(`ok · ${what}`);
}

const HOME = path.join(root, 'home');
const CWD = '/tmp/film-repo';
const SID = 'sess-parse-test';
const dir = subagentsDir(HOME, CWD, SID);
mkdirSync(dir, { recursive: true });

const at = '2026-11-29T10:00:00.000Z';
const toolCall = (id: string, name: string, input: unknown) => JSON.stringify({ type: 'assistant', isSidechain: true, timestamp: at, message: { role: 'assistant', content: [{ type: 'tool_use', id, name, input }] } });
const result = (id: string, content: unknown, isError = false) => JSON.stringify({ type: 'user', isSidechain: true, timestamp: at, message: { role: 'user', content: [{ type: 'tool_result', tool_use_id: id, content, ...(isError ? { is_error: true } : {}) }] } });
const words = (text: string) => JSON.stringify({ type: 'assistant', isSidechain: true, timestamp: at, message: { role: 'assistant', content: [{ type: 'text', text }] } });
const bigImage = [{ type: 'image', source: { type: 'base64', media_type: 'image/png', data: 'A'.repeat(2_000_000) } }];

function tracker(card: string, agentId: string, running: boolean): TaskTracker {
  const t = new TaskTracker();
  t.spawn(card, { description: 'faces · C01', run_in_background: true }, at);
  t.agentResult(card, `Async agent launched successfully.\nagentId: ${agentId}`, false, { status: 'async_launched', agentId }, at);
  if (!running) t.notified(agentId, card, 'completed', 'done', 'all done', at);
  return t;
}

async function main(): Promise<void> {
  // a finished job
  const A = 'agentaaaa';
  const fileA = path.join(dir, `agent-${A}.jsonl`);
  writeFileSync(fileA, [
    JSON.stringify({ type: 'user', isSidechain: true, timestamp: at, message: { role: 'user', content: 'You are making faces "type":"tool_use" in a prompt' } }),
    toolCall('t1', 'Bash', { command: 'ls', description: 'List the films' }),
    result('t1', bigImage),
    toolCall('t2', 'mcp__higgsfield__generate_image_batch', { requests: [{}, {}, {}] }),
    result('t2', JSON.stringify({ jobs: [{ job_id: 'j1aaaaaaaa', status: 'queued' }] })),
    toolCall('t3', 'mcp__higgsfield__jobs_wait', { job_ids: ['j1aaaaaaaa', 'j2aaaaaaaa', 'j3aaaaaaaa'] }),
    result('t3', JSON.stringify([{ job_id: 'j1aaaaaaaa', status: 'completed' }, { job_id: 'j2aaaaaaaa', status: 'completed' }, { job_id: 'j3aaaaaaaa', status: 'failed' }])),
    toolCall('t4', 'Read', { file_path: '/x/brief.md' }),
    result('t4', 'File does not exist.', true),
    words('All three faces made.'),
    '',
  ].join('\n'));
  const T = 1_764_000_000; // a whole second: the mtime is set again to exactly this below
  utimesSync(fileA, T, T);
  subagentParseCache.clear();
  const t1 = tracker('cardA', A, false);
  await t1.fillFromSubagents(CWD, SID, HOME);
  const steps = t1.get('cardA')!.steps.map((s) => s.text);
  check('four steps, one per tool call', steps.length === 4, steps);
  check('the Bash step reads as in the main thread', /^Bash/.test(steps[0]), steps[0]);
  check('the batch says how many jobs it submits', /generate_image_batch · 3 jobs$/.test(steps[1]), steps[1]);
  check('the wait counts what landed of the batch, and the failure', /jobs_wait · 2\/3 · 1 failed$/.test(steps[2]), steps[2]);
  check('a failed call says so', /failed/.test(steps[3]), steps[3]);
  check('the finished card keeps its done line with the count', t1.get('cardA')!.liveLine === 'done · 4 tool calls', t1.get('cardA')!.liveLine);
  check('the parse is kept, one file', subagentParseCache.size() === 1);

  // another tracker: the file is not read again while its size and mtime stay (its bytes are now garbage of the same size)
  writeFileSync(fileA, 'x'.repeat(statSync(fileA).size));
  utimesSync(fileA, T, T);
  const t2 = tracker('cardA', A, false);
  await t2.fillFromSubagents(CWD, SID, HOME);
  check('a second reader takes the kept parse, not the file', JSON.stringify(t2.get('cardA')!.steps.map((s) => s.text)) === JSON.stringify(steps), t2.get('cardA')!.steps);

  // a running job: read once, then only what it wrote since
  const B = 'agentbbbb';
  const fileB = path.join(dir, `agent-${B}.jsonl`);
  writeFileSync(fileB, [toolCall('u1', 'Bash', { command: 'ls', description: 'Look at the folder' }), result('u1', 'ok'), toolCall('u2', 'mcp__higgsfield__generate_image_batch', { requests: [{}, {}] }), ''].join('\n'));
  const t3 = tracker('cardB', B, true);
  await t3.fillFromSubagents(CWD, SID, HOME);
  check('the running card has its two steps', t3.get('cardB')!.steps.length === 2, t3.get('cardB')!.steps);
  // spoil the part already read (same length), then append: only the new lines may be parsed
  const firstLen = statSync(fileB).size;
  writeFileSync(fileB, 'y'.repeat(firstLen - 1) + '\n');
  appendFileSync(fileB, [result('u2', 'queued'), toolCall('u3', 'mcp__higgsfield__jobs_wait', { job_ids: ['k1aaaaaaaa', 'k2aaaaaaaa'] }), result('u3', JSON.stringify([{ job_id: 'k1aaaaaaaa', status: 'completed' }])), ''].join('\n'));
  await t3.fillFromSubagents(CWD, SID, HOME);
  const s3 = t3.get('cardB')!.steps.map((s) => s.text);
  check('the grown file adds its new step and keeps the old ones', s3.length === 3 && /^Bash/.test(s3[0]), s3);
  check('the wait counts against the batch read before', /jobs_wait · 1\/2$/.test(s3[2]), s3[2]);
  check('the live line follows the newest step', t3.get('cardB')!.liveLine === s3[2], t3.get('cardB')!.liveLine);
  // a half-written last line waits for its end
  appendFileSync(fileB, toolCall('u4', 'Read', { file_path: '/x/a.md' }).slice(0, 30));
  await t3.fillFromSubagents(CWD, SID, HOME);
  check('a half-written line is not taken', t3.get('cardB')!.steps.length === 3, t3.get('cardB')!.steps.length);
  appendFileSync(fileB, toolCall('u4', 'Read', { file_path: '/x/a.md' }).slice(30) + '\n');
  await t3.fillFromSubagents(CWD, SID, HOME);
  check('its end completes it', t3.get('cardB')!.steps.length === 4 && /^Read/.test(t3.get('cardB')!.steps[3].text), t3.get('cardB')!.steps);
  console.log(`subagent-parse-test: ${checks} checks passed`);
}

main().catch((e) => { console.error(e); process.exitCode = 1; }).finally(() => rmSync(root, { recursive: true, force: true }));
