// npx tsx scripts/keeper-paths-test.ts
// Where a keeper logs (src/server/keeper/protocol.ts keeperPaths, docs/keeper.md): the live folder logs to keeper.log
// in ~/Library/Logs/hitchcock-harness; a dry run (a test, a sample server, the build's smoke check) logs inside its own
// data folder, so it never leaves a stray file in the real logs folder (round 2 of the keeper review found one);
// another folder in live mode gets keeper-<hash>.log; HARNESS_KEEPER_LOG overrides each. Pure: nothing is started.
import os from 'node:os';
import path from 'node:path';
import { keeperPaths } from '../src/server/keeper/protocol';

let checks = 0;
function check(what: string, ok: boolean, got = ''): void {
  checks++;
  console.log(`${ok ? 'ok' : 'FAIL'} · ${what}${got ? ` · ${got}` : ''}`);
  if (!ok) throw new Error(`failed: ${what}`);
}
// an environment of only these variables (Next's ProcessEnv type asks for NODE_ENV)
const E = (o: Record<string, string> = {}): NodeJS.ProcessEnv => o as unknown as NodeJS.ProcessEnv;
const logs = path.join(os.homedir(), 'Library', 'Logs', 'hitchcock-harness');
const live = keeperPaths(path.join(process.cwd(), 'harness'), 'live', E());
check('the live folder: keeper.log in the logs folder', live.log === path.join(logs, 'keeper.log'), live.log);
const dry = keeperPaths('/tmp/hh-x', 'dryrun', E());
check('a dry run: keeper-dryrun.log inside its own folder', dry.log === '/tmp/hh-x/keeper-dryrun.log', dry.log);
const dryReal = keeperPaths(path.join(process.cwd(), 'harness'), 'dryrun', E());
check('a dry run on the real folder: inside it too, never in the logs folder', !dryReal.log.startsWith(logs), dryReal.log);
const other = keeperPaths('/tmp/hh-y', 'live', E());
check('another folder in live mode: keeper-<hash>.log in the logs folder', /^keeper-[0-9a-f]{8}\.log$/.test(path.basename(other.log)) && path.dirname(other.log) === logs, other.log);
const set = keeperPaths('/tmp/hh-x', 'dryrun', E({ HARNESS_KEEPER_LOG: '/tmp/k.log' }));
check('HARNESS_KEEPER_LOG overrides', set.log === '/tmp/k.log', set.log);
console.log(`\n${checks} checks passed`);
