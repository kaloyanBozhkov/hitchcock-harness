// npx tsx scripts/keeper-ctl.ts status | restart-when-idle | cancel   (docs/keeper.md)
// Talks to the keeper of this folder's harness data (HARNESS_DIR, HARNESS_ALMA_DRYRUN as the web app has them) without
// ever starting one. "restart-when-idle" with the web app stopped is how the keeper is ended for good (going back to
// the in-process way): it exits once every Alma is idle, and nothing starts it again until a web app with
// HARNESS_KEEPER=1 does.
import { KeeperClient } from '../src/server/keeper/client';

async function main(): Promise<void> {
  const what = process.argv[2] ?? 'status';
  const c = new KeeperClient({ spawn: false, watch: true });
  try {
    const r = what === 'status' ? await c.call('status')
      : what === 'restart-when-idle' ? await c.call('restartWhenIdle', undefined, { on: true })
        : what === 'cancel' ? await c.call('restartWhenIdle', undefined, { on: false })
          : undefined;
    if (r === undefined) { console.log('usage: keeper-ctl status | restart-when-idle | cancel'); process.exitCode = 2; return; }
    console.log(JSON.stringify(r, null, 2));
  } catch (e) {
    console.log(`no keeper answered on ${c.paths.socket}: ${e instanceof Error ? e.message : String(e)}`);
    process.exitCode = 1;
  } finally {
    c.close();
  }
}
void main();
