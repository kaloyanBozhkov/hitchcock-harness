#!/usr/bin/env node
// A stand-in for `claude -p --input-format stream-json` (tests only; HARNESS_CLAUDE_BIN points here). It speaks the
// stream shapes of docs/claude-p.md and writes a transcript the history reader understands, so the real AlmaSession
// runs against it (scripts/keeper-test.ts). Never spends, never reaches a network. Words in a message steer it:
//   #steps:<n>:<ms>   a slow turn: n steps, each a partial text, the final text, a Bash call and its result, ms apart
//   #agent:<ms>       a background sub-agent: task_started, progress steps, its end after ms, then a turn of its own
//   #use:<share>      a rate_limit_event at that share of the five-hour window
//   #limit:<unix s>   a sub-agent, then the limit refuses a request (the CLI's message, event and result)
//   #ownturn:<steps>:<ms>:<agent ms>   the turn the CLI takes by itself when a sub-agent ends is slow (steps ms apart)
//                     and starts another sub-agent of agent ms (0: none); it begins 600 ms after the end, and the
//                     second sub-agent's own turn is short
//   #slowexit:<ms>    after stdin closes and everything is done, it waits ms before it exits
// Anything else: a short answer. Control requests: interrupt ends the turn, stop_task ends a sub-agent, set_model ok.
// Closing stdin: the turn and any sub-agent finish, then it exits. Its transcript goes to CLAUDE_CONFIG_DIR (it refuses
// to run without one, so it can never write in ~/.claude). FAKE_LOG: a line per start, message, control and exit.
import { appendFileSync, mkdirSync } from 'node:fs';
import path from 'node:path';
import { createInterface } from 'node:readline';

const argv = process.argv;
const configDir = process.env.CLAUDE_CONFIG_DIR;
if (!configDir) { process.stderr.write('fake-claude: CLAUDE_CONFIG_DIR is not set; refusing to write anywhere\n'); process.exit(3); }
const sid = argv.includes('--resume') ? argv[argv.indexOf('--resume') + 1] : `fake-${process.pid}-${Date.now().toString(36)}`;
const dir = path.join(configDir, 'projects', process.cwd().replace(/[^A-Za-z0-9]/g, '-'));
const subs = path.join(dir, sid, 'subagents');
mkdirSync(subs, { recursive: true });
const transcript = path.join(dir, `${sid}.jsonl`);
const log = (o) => { if (process.env.FAKE_LOG) appendFileSync(process.env.FAKE_LOG, JSON.stringify({ pid: process.pid, configDir, at: Date.now(), ...o }) + '\n'); };
process.stdout.on('error', () => undefined); // the keeper is gone: carry on as the CLI would, writing the transcript
if (process.env.FAKE_IGNORE_TERM === '1') process.on('SIGTERM', () => log({ kind: 'sigterm-ignored' }));
process.on('exit', (code) => log({ kind: 'exit', code }));
log({ kind: 'start', resume: argv.includes('--resume') ? sid : null, model: argv.includes('--model') ? argv[argv.indexOf('--model') + 1] : null });

let n = 0;
const uid = (what) => `${sid}-${what}-${++n}`;
let total = 0;
const write = (o) => { try { process.stdout.write(JSON.stringify({ session_id: sid, ...o }) + '\n'); } catch { /* gone */ } };
const record = (o) => appendFileSync(transcript, JSON.stringify({ sessionId: sid, timestamp: new Date().toISOString(), cwd: process.cwd(), ...o }) + '\n');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function init() {
  write({ type: 'system', subtype: 'init', uuid: uid('init'), cwd: process.cwd(), model: 'fake-model', permissionMode: 'default', apiKeySource: 'none', tools: [], mcp_servers: [{ name: 'higgsfield', status: configDir.endsWith('acct2') ? 'needs-auth' : 'connected', source: 'user' }] });
}
/** One text block: partial deltas, then the final assistant message; in the transcript as the CLI writes it. */
async function say(text, parent = null) {
  const mid = `msg_${uid('m')}`;
  if (!parent) {
    write({ type: 'stream_event', uuid: uid('se'), parent_tool_use_id: null, event: { type: 'message_start', message: { id: mid } } });
    write({ type: 'stream_event', uuid: uid('se'), parent_tool_use_id: null, event: { type: 'content_block_start', index: 0, content_block: { type: 'text', text: '' } } });
    const words = text.split(' ');
    for (let i = 0; i < words.length; i++) {
      write({ type: 'stream_event', uuid: uid('se'), parent_tool_use_id: null, event: { type: 'content_block_delta', index: 0, delta: { type: 'text_delta', text: (i ? ' ' : '') + words[i] } } });
      await sleep(5);
    }
  }
  const u = uid('a');
  const message = { id: mid, role: 'assistant', model: 'fake-model', content: [{ type: 'text', text }] };
  write({ type: 'assistant', uuid: u, parent_tool_use_id: parent, message });
  if (!parent) record({ type: 'assistant', uuid: u, message });
}
function tool(id, name, input, parent = null) {
  const u = uid('a');
  const message = { id: `msg_${uid('m')}`, role: 'assistant', model: 'fake-model', content: [{ type: 'tool_use', id, name, input }] };
  write({ type: 'assistant', uuid: u, parent_tool_use_id: parent, message });
  if (!parent) record({ type: 'assistant', uuid: u, message });
}
function toolResult(id, content, parent = null, extra = {}) {
  const u = uid('u');
  const message = { role: 'user', content: [{ type: 'tool_result', tool_use_id: id, content, is_error: false }] };
  write({ type: 'user', uuid: u, parent_tool_use_id: parent, message, ...extra });
  if (!parent) record({ type: 'user', uuid: u, message, ...extra });
}
function result(extra = {}) {
  log({ kind: 'result' });
  total = Math.round((total + 0.01) * 100) / 100;
  write({ type: 'result', subtype: 'success', is_error: false, uuid: uid('r'), duration_ms: 5, num_turns: 1, total_cost_usd: total, ...extra });
}
const usage = (u, reset, status = 'allowed') => write({ type: 'rate_limit_event', uuid: uid('rl'), rate_limit_info: { status, resetsAt: reset, rateLimitType: 'five_hour', isUsingOverage: false, unifiedWindows: { five_hour: { utilization: u, resetsAt: reset, status }, seven_day: { utilization: 0.1, resetsAt: reset + 86400, status: 'allowed' } } } });

// ---- the turn in hand, and the sub-agents

let turn = null;           // { stop: boolean }
const agents = new Map();  // task id → { toolUseId, timer, desc }
let stdinClosed = false;
const queue = [];
let ownTurn = null;        // { steps, ms, agentMs }: the next turn of its own is slow (#ownturn)
let exitDelay = 20;        // #slowexit

function maybeExit() {
  if (stdinClosed && !turn && !agents.size && !queue.length) setTimeout(() => { if (!turn && !agents.size && !queue.length) process.exit(0); }, exitDelay);
}
function bgChanged() {
  write({ type: 'system', subtype: 'background_tasks_changed', uuid: uid('bg'), tasks: [...agents.keys()].map((task_id) => ({ task_id, task_type: 'local_agent' })) });
}

function startAgent(ms, desc) {
  const toolUseId = `toolu_${uid('ag')}`;
  const taskId = `t${uid('task').replace(/[^a-z0-9]/gi, '').slice(-12)}`;
  tool(toolUseId, 'Agent', { description: desc, prompt: '…', run_in_background: true });
  write({ type: 'system', subtype: 'task_started', uuid: uid('ts'), task_id: taskId, tool_use_id: toolUseId, description: desc, task_type: 'local_agent', is_backgrounded: true });
  toolResult(toolUseId, [{ type: 'text', text: `Async agent launched successfully. agentId: ${taskId}` }], null, { tool_use_result: { isAsync: true, status: 'async_launched', agentId: taskId } });
  const a = { toolUseId, desc, timers: [] };
  agents.set(taskId, a);
  bgChanged();
  const stepEvery = Math.max(50, Math.floor(ms / 3));
  for (let i = 1; i <= 2; i++) {
    a.timers.push(setTimeout(() => {
      const tid = `toolu_${uid('sub')}`;
      tool(tid, 'Bash', { command: `sleep 1; echo ${i}`, description: `sub step ${i}` }, toolUseId);
      write({ type: 'system', subtype: 'task_progress', uuid: uid('tp'), task_id: taskId, tool_use_id: toolUseId, description: `Running sub step ${i}`, usage: { total_tokens: 100 * i, tool_uses: i, duration_ms: i * stepEvery }, last_tool_name: 'Bash' });
      toolResult(tid, `${i}`, toolUseId);
    }, i * stepEvery));
  }
  a.timers.push(setTimeout(() => endAgent(taskId, 'completed', `${desc} finished`), ms));
  return { taskId, toolUseId };
}
function endAgent(taskId, status, summary) {
  const a = agents.get(taskId);
  if (!a) return;
  a.timers.forEach(clearTimeout);
  agents.delete(taskId);
  write({ type: 'system', subtype: 'task_updated', uuid: uid('tu'), task_id: taskId, patch: { status, end_time: Date.now() } });
  write({ type: 'system', subtype: 'task_notification', uuid: uid('tn'), task_id: taskId, tool_use_id: a.toolUseId, status, summary, usage: { total_tokens: 300, tool_uses: 2, duration_ms: 1000 } });
  bgChanged();
  // the CLI takes a turn of its own with the result, when Alma is idle (and only then)
  const note = `<task-notification><task-id>${taskId}</task-id><tool-use-id>${a.toolUseId}</tool-use-id><status>${status}</status><summary>${summary}</summary></task-notification>`;
  queue.push({ own: true, text: note });
  // a slow turn of its own (#ownturn) starts a moment later, as the real CLI's can (its first line came 0.5 s after)
  if (ownTurn) setTimeout(() => void pump(), 600);
  else pump();
}

async function runTurn(item) {
  const text = item.text;
  init();
  if (item.own) {
    record({ type: 'user', uuid: uid('u'), message: { role: 'user', content: text } });
    const o = ownTurn;
    ownTurn = null;
    if (o) {
      log({ kind: 'own-turn' });
      for (let i = 1; i <= o.steps; i++) {
        await say(`Looking at what the sub-agent made, ${i} of ${o.steps}.`);
        const tid = `toolu_${uid('t')}`;
        tool(tid, 'Bash', { command: `ls own${i}`, description: `Look ${i}` });
        await sleep(o.ms);
        toolResult(tid, `own${i}.txt`);
      }
      if (o.agentMs) startAgent(o.agentMs, 'second look');
    }
    await say('The sub-agent finished.');
    result();
    return;
  }
  const ot = /#ownturn:(\d+):(\d+):(\d+)/.exec(text);
  if (ot) ownTurn = { steps: Number(ot[1]), ms: Number(ot[2]), agentMs: Number(ot[3]) };
  const se = /#slowexit:(\d+)/.exec(text);
  if (se) exitDelay = Number(se[1]);
  const u = /#use:([\d.]+)/.exec(text);
  if (u) usage(Number(u[1]), Math.round(Date.now() / 1000) + 3600);
  const lim = /#limit:(\d+)/.exec(text);
  if (lim) {
    const reset = Number(lim[1]);
    startAgent(60_000, 'previz · S3');
    const words = "You've hit your 5-hour limit · resets 3pm";
    write({ type: 'assistant', uuid: uid('a'), parent_tool_use_id: null, error: 'rate_limit', is_api_error_message: true, api_error_status: 429, api_error: 'usage_limit_reached', api_error_params: { rate_limit_info: { status: 'rejected', rateLimitType: 'five_hour', resetsAt: reset } }, message: { id: `msg_${uid('m')}`, role: 'assistant', content: [{ type: 'text', text: words }] } });
    usage(1, reset, 'rejected');
    result({ is_error: true, result: words, api_error_status: 429 });
    return;
  }
  const ag = /#agent:(\d+)/.exec(text);
  if (ag) startAgent(Number(ag[1]), 'faces · C01 round 2');
  const st = /#steps:(\d+):(\d+)/.exec(text);
  if (st) {
    const steps = Number(st[1]);
    const ms = Number(st[2]);
    for (let i = 1; i <= steps; i++) {
      if (turn?.stop) break;
      await say(`Step ${i} of ${steps}: looking at the film.`);
      const tid = `toolu_${uid('t')}`;
      tool(tid, 'Bash', { command: `ls step${i}`, description: `List step ${i}` });
      await sleep(ms);
      if (turn?.stop) break;
      toolResult(tid, `step${i}.txt`);
    }
    if (turn?.stop) { result({ subtype: 'error_during_execution', is_error: true, errors: ['interrupted'] }); return; }
    await say(`Done after ${steps} steps.`);
    result();
    return;
  }
  await say(`Echo: ${text.replace(/<harness-[\s\S]*?<\/harness-[a-z]+>\s*/g, '').slice(0, 60)}`);
  result();
}

async function pump() {
  if (turn || !queue.length) return;
  const item = queue.shift();
  turn = { stop: false };
  try { await runTurn(item); } finally { turn = null; }
  if (queue.length) void pump();
  else maybeExit();
}

const rl = createInterface({ input: process.stdin });
rl.on('close', () => { stdinClosed = true; log({ kind: 'stdin-closed' }); maybeExit(); });
rl.on('line', (l) => {
  let msg;
  try { msg = JSON.parse(l); } catch { return; }
  if (msg.type === 'control_request') {
    const r = msg.request ?? {};
    log({ kind: 'control', subtype: r.subtype });
    if (r.subtype === 'interrupt' && turn) turn.stop = true;
    if (r.subtype === 'stop_task' && agents.has(r.task_id)) setTimeout(() => endAgent(r.task_id, 'stopped', 'stopped'), 10);
    // as the CLI writes it: the line starts with its type (process.ts tells a control response by that)
    try { process.stdout.write(JSON.stringify({ type: 'control_response', response: { subtype: 'success', request_id: msg.request_id, response: {} } }) + '\n'); } catch { /* gone */ }
    return;
  }
  if (msg.type === 'control_response') return;
  const text = msg.message?.content?.[0]?.text ?? '';
  log({ kind: 'line', uuid: msg.uuid, text });
  record({ type: 'user', uuid: msg.uuid, message: { role: 'user', content: text } });
  queue.push({ own: false, text });
  void pump();
});
setInterval(() => {}, 60_000);
