// npx tsx scripts/keeper-ctl-test.ts   (run from the harness folder; docs/built-app.md, What needs a swap)
// A keeper keeps the HARNESS_CLAUDE_BIN and HARNESS_FILM_REPO it started with. After .env.local changes them, a client
// with the new values is refused ("wrong keeper"); keeper-ctl must still reach it with the keeper's own values, so it
// can be told to restart. A dry-run keeper in its own short temp folder (never the live one), started by this test and
// stopped by keeper-ctl itself (or, if a check fails, by its exact pid after its command line is checked).
import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { keeperValue } from './keeper-ctl';

const WT = process.cwd();
if (!existsSync(path.join(WT, 'src/server/keeper/main.ts'))) { console.log('run from the harness folder'); process.exit(2); }
// short: a unix socket path is limited to about 104 bytes
const root = mkdtempSync('/tmp/hh-kc-');
const harness = path.join(root, 'h');
const repo = path.join(root, 'repo');
mkdirSync(repo, { recursive: true }); writeFileSync(path.join(repo, 'films.txt'), '');
for (const k of ['MOCK', 'HARNESS_KEEPER_BUNDLE', 'HARNESS_CLAUDE_ACCOUNTS', 'ANTHROPIC_API_KEY']) delete process.env[k];
Object.assign(process.env, {
  HARNESS_DIR: harness, HARNESS_ALMA_DRYRUN: '1', HARNESS_FILM_REPO: repo, HARNESS_CLAUDE_BIN: '/bin/echo',
  HARNESS_KEEPER_LOG: path.join(root, 'keeper.log'), HARNESS_KEEPER: '1',
});

let checks = 0;
function check(what: string, ok: boolean, got = ''): void {
  checks++;
  console.log(`${ok ? 'ok' : 'FAIL'} · ${what}${got ? ` · ${got.slice(0, 600)}` : ''}`);
  if (!ok) throw new Error(`failed: ${what}`);
}
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
const cmdOf = (pid: number): string => { try { return execFileSync('/bin/ps', ['-ww', '-o', 'command=', '-p', String(pid)], { encoding: 'utf8' }).trim(); } catch { return ''; } };
const ctl = (what: string, env: Record<string, string>): string => {
  try {
    return execFileSync(path.join(WT, 'node_modules/.bin/tsx'), ['scripts/keeper-ctl.ts', what], { cwd: WT, env: { ...process.env, ...env }, encoding: 'utf8', timeout: 30000 });
  } catch (e) { return String((e as { stdout?: string }).stdout ?? e); }
};

async function main(): Promise<void> {
  console.log('== the refusal is read');
  check('claudeBin', JSON.stringify(keeperValue('wrong keeper: claudeBin differs (/new/claude asked, this keeper has /old/claude (2))')) === JSON.stringify({ key: 'claudeBin', value: '/old/claude (2)' }));
  check('filmRepo', keeperValue('wrong keeper: filmRepo differs (/a asked, this keeper has /b)')?.value === '/b');
  check('another data folder is not adopted', keeperValue('wrong keeper: harnessDir differs (/a asked, this keeper has /b)') === undefined);

  const { KeeperClient } = await import('../src/server/keeper/client');
  const c = new KeeperClient({ spawn: true });
  let kpid = 0;
  try {
    const st = (await c.call('status')) as { pid: number };
    kpid = st.pid;
    check('a dry-run keeper of the temp folder is up', cmdOf(kpid).includes(`hitchcock-harness-keeper ${harness} dryrun`), cmdOf(kpid));
    c.close();

    console.log('== .env.local changed the claude binary and the film repo since the keeper started');
    const changed = { HARNESS_CLAUDE_BIN: '/bin/cat', HARNESS_FILM_REPO: path.join(root, 'other-repo') };
    const s = ctl('status', changed);
    check('keeper-ctl status reaches it with its own values and says so', s.includes('started with HARNESS_CLAUDE_BIN=/bin/echo') && s.includes(`started with HARNESS_FILM_REPO=${repo}`) && s.includes(`"pid": ${kpid}`), s);
    const r = ctl('restart-when-idle', changed);
    check('keeper-ctl restart-when-idle is taken', r.includes('"restartPending": true'), r);
    let gone = false;
    for (let i = 0; i < 100 && !gone; i++) { gone = !cmdOf(kpid).includes(harness); if (!gone) await sleep(100); }
    check('the keeper exits (every Alma idle)', gone, cmdOf(kpid));
    const none = ctl('status', changed);
    check('afterwards no keeper answers, and keeper-ctl started none', none.includes('no keeper answered'), none);
  } finally {
    c.close();
    if (kpid && cmdOf(kpid).includes(`hitchcock-harness-keeper ${harness} dryrun`)) { process.kill(kpid, 'SIGTERM'); console.log(`stopped the test keeper ${kpid}`); }
    if (process.env.KEEP !== '1') rmSync(root, { recursive: true, force: true });
  }
  console.log(`\n${checks} checks passed`);

}
main().then(() => process.exit(0), (e: unknown) => { console.error(e); process.exit(1); });
