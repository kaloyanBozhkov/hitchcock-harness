// npm run phonebar:test
// The phone's folded thread bar and Enter key (src/components/shell/phoneBar.ts): the bar reads Alma's
// state from the thread's events and tasks (sending, working with her step, done with the time, failed); Enter is a
// new line on a touch-first device and Send elsewhere.
import { barState, clockWords, enterAction, LONG_WAIT_MS, longWait, longWaitWords, stepOf, waitWords } from '../src/components/shell/phoneBar';
import type { TaskCard, ThreadEvent } from '../src/server/types';

let bad = 0, n = 0;
const ok = (name: string, cond: boolean, got?: unknown): void => { n++; if (!cond) { bad++; console.error(`✗ ${name}${got === undefined ? '' : `: ${JSON.stringify(got)}`}`); } };

const T0 = Date.parse('2026-11-21T10:00:00Z');
const at = (s: number) => new Date(T0 + s * 1000).toISOString();
const user: ThreadEvent = { kind: 'user', id: 'u1', at: at(0), text: 'make it shorter' };
const tool: ThreadEvent = { kind: 'tool_use', id: 't1', at: at(2), name: 'Read', summary: 'Read story.md' };
const agent: ThreadEvent = { kind: 'tool_use', id: 't2', at: at(3), name: 'Agent', summary: 'Agent · write prompts' };
const said: ThreadEvent = { kind: 'assistant_text', id: 'a1', at: at(4), text: 'On it.' };
const done: ThreadEvent = { kind: 'result', id: 'r1', at: at(9), ok: true, sessionId: 's' };
const failed: ThreadEvent = { kind: 'result', id: 'r2', at: at(9), ok: false, sessionId: 's' };
const err: ThreadEvent = { kind: 'error', id: 'e1', at: at(9), text: 'Alma stopped' };
const task = (id: string, state: TaskCard['state'], title = 'Alma › Scene 3 prompts'): TaskCard => ({ id, state, title, startedAt: at(3) } as TaskCard);

ok('idle: nothing yet', barState([], [], { sending: false }).kind === 'idle');
// a take in flight shows once her turn is over, never over a working or failed one
const rend = barState([user, done], [], { sending: false, rendering: 'S3 take 3 rendering' });
ok('rendering: a take in flight after a turn that ended well', rend.kind === 'rendering' && rend.what === 'S3 take 3 rendering', rend);
ok('rendering: also with no turn yet', barState([], [], { sending: false, rendering: 'S3 take 3 rendering' }).kind === 'rendering');
ok('rendering: her working turn comes first', barState([user], [], { sending: false, workingSince: T0, rendering: 'x' }).kind === 'working');
ok('rendering: a failed turn comes first', barState([user, failed], [], { sending: false, rendering: 'x' }).kind === 'failed');
ok('sending: the POST is out, the message not back', barState([], [], { sending: true, workingSince: T0 }).kind === 'sending');
const got = barState([user], [], { sending: false, workingSince: T0 });
ok('working: the message reached her', got.kind === 'working' && got.step === 'got your message', got);
ok('working: the message is back while the POST still closes', barState([user], [], { sending: true, workingSince: T0 }).kind === 'working');
const step = barState([user, tool], [], { sending: false, workingSince: T0 });
ok('working: her newest step', step.kind === 'working' && step.step === 'Read story.md', step);
ok('working: a step not starting with its tool name gets it', stepOf([user, { ...tool, summary: 'story.md' } as ThreadEvent], []) === 'Read · story.md');
ok('working: an Agent spawn is not a step (its card is)', stepOf([user, agent], []) === 'got your message');
ok('working: writing', stepOf([user, tool, said], []) === 'writing to you');
ok('working: one sub-agent, its title without "Alma ›"', stepOf([user, tool], [task('k1', 'running')]) === 'Scene 3 prompts');
ok('working: two sub-agents', stepOf([user], [task('k1', 'running'), task('k2', 'running')]) === '2 sub-agents running');
const sub = barState([user, done], [task('k1', 'running')], { sending: false });
ok('working: sub-agents still run after her turn ended', sub.kind === 'working' && sub.step === 'Scene 3 prompts', sub);
const q = barState([user, done], [task('k1', 'queued')], { sending: false });
ok('working: a queued sub-agent', q.kind === 'working' && q.step === '1 queued', q);
ok('working: a finished sub-agent is not', barState([user, done], [task('k1', 'done')], { sending: false }).kind === 'done');
const d = barState([user, tool, said, done], [], { sending: false });
ok('done, with the time of the result', d.kind === 'done' && d.at === at(9), d);
ok('failed: a failed result', barState([user, failed], [], { sending: false }).kind === 'failed');
ok('failed: an error', barState([user, err], [], { sending: false }).kind === 'failed');
ok('a new message after the last result is not "done"', barState([user, done, { ...user, id: 'u2', at: at(20) }], [], { sending: false }).kind === 'idle');
ok('a long step is cut short', stepOf([user, { ...tool, summary: `Read ${'x'.repeat(80)}` } as ThreadEvent], []).length <= 48);

const noon = new Date(2026, 10, 21, 14, 32).toISOString();
ok('clock: today is the time', clockWords(noon, new Date(2026, 10, 21, 18, 0).getTime()) === '14:32', clockWords(noon));
ok('clock: another day has the date', clockWords(noon, new Date(2026, 10, 22, 9, 0).getTime()) === '21 Nov 14:32', clockWords(noon, new Date(2026, 10, 22, 9, 0).getTime()));

// the long-wait line under "Alma is working…": one tool call of her turn running past LONG_WAIT_MS
const bash: ThreadEvent = { kind: 'tool_use', id: 'b1', at: at(2), name: 'Bash', summary: 'Bash · Render master v12 and wait' };
const bashDone: ThreadEvent = { kind: 'tool_result', id: 'result:b1', at: at(64), toolUseId: 'b1', summary: 'moved to the background', ok: true };
ok('long wait: the threshold is more than the one-minute cap', LONG_WAIT_MS === 70_000);
ok('long wait: none before the threshold', longWait([user, bash], T0 + 2000 + LONG_WAIT_MS) === undefined);
const lw = longWait([user, bash], T0 + 2000 + 125_000);
ok('long wait: past it, the call\'s own description and how long', !!lw && lw.what === 'Render master v12 and wait' && lw.ms === 125_000, lw);
ok('long wait: the words', !!lw && longWaitWords(lw) === 'Waiting 2 min 5 s on “Render master v12 and wait”', lw && longWaitWords(lw));
ok('long wait: none once the call has its result', longWait([user, bash, bashDone], T0 + 300_000) === undefined);
ok('long wait: a call of an earlier turn does not count', longWait([user, bash, done, { ...user, id: 'u2', at: at(20) }], T0 + 300_000) === undefined);
ok('long wait: a call left open before a result does not count', longWait([bash, done], T0 + 300_000) === undefined);
const mcp: ThreadEvent = { kind: 'tool_use', id: 'm1', at: at(5), name: 'mcp__higgsfield__jobs_wait', summary: 'higgsfield · jobs_wait' };
const lw2 = longWait([user, tool, { kind: 'tool_result', id: 'result:t1', at: at(3), toolUseId: 't1', summary: 'ok', ok: true }, mcp], T0 + 5000 + 80_000);
ok('long wait: any tool, named by its summary', !!lw2 && lw2.what === 'higgsfield · jobs_wait', lw2);
const two: ThreadEvent = { kind: 'tool_use', id: 'b2', at: at(30), name: 'Bash', summary: 'Bash · second' };
ok('long wait: of two open calls, the oldest', longWait([user, bash, two], T0 + 200_000)?.what === 'Render master v12 and wait');
ok('wait words', waitWords(45_000) === '45 s' && waitWords(65_000) === '1 min 5 s' && waitWords(120_000) === '2 min' && waitWords(725_000) === '12 min', [waitWords(45_000), waitWords(65_000), waitWords(120_000), waitWords(725_000)]);

const key = (k: string, shiftKey = false, isComposing = false) => ({ key: k, shiftKey, isComposing });
ok('desktop: Enter sends', enterAction(key('Enter'), false) === 'send');
ok('desktop: Shift+Enter is a new line', enterAction(key('Enter', true), false) === 'newline');
ok('phone: Enter is a new line', enterAction(key('Enter'), true) === 'newline');
ok('phone: Shift+Enter is a new line', enterAction(key('Enter', true), true) === 'newline');
ok('composing: never a send', enterAction(key('Enter', false, true), false) === 'newline');
ok('another key', enterAction(key('a'), true) === 'other');

console.log(`${n - bad}/${n} ok`);
if (bad) process.exit(1);
