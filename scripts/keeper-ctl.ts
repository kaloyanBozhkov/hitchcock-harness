// npx tsx scripts/keeper-ctl.ts status | restart-when-idle | cancel   (docs/keeper.md)
// Talks to the keeper of this folder's harness data (HARNESS_DIR, HARNESS_ALMA_DRYRUN as the web app has them) without
// ever starting one. "restart-when-idle" with the web app stopped is how the keeper is ended for good (going back to
// the in-process way): it exits once every Alma is idle, and nothing starts it again until a web app with
// HARNESS_KEEPER=1 does.
// A keeper keeps the HARNESS_CLAUDE_BIN and HARNESS_FILM_REPO it started with. When .env.local has changed them since,
// the keeper refuses a client with the new values ("wrong keeper: claudeBin differs (… asked, this keeper has …)"):
// this tool then speaks to it again with the keeper's own values, so it can still be asked to restart (and the next
// keeper starts with the new ones). It never adopts another data folder or mode: that is another keeper.
import { KeeperClient } from '../src/server/keeper/client';

const ENV_OF = { claudeBin: 'HARNESS_CLAUDE_BIN', filmRepo: 'HARNESS_FILM_REPO' } as const;

/** From a refusal, the keeper's own value of claudeBin or filmRepo, or undefined. */
export function keeperValue(error: string): { key: keyof typeof ENV_OF; value: string } | undefined {
  const m = /wrong keeper: (claudeBin|filmRepo) differs \(.* asked, this keeper has (.*)\)$/.exec(error);
  return m ? { key: m[1] as keyof typeof ENV_OF, value: m[2] } : undefined;
}

async function main(): Promise<void> {
  const what = process.argv[2] ?? 'status';
  if (!['status', 'restart-when-idle', 'cancel'].includes(what)) { console.log('usage: keeper-ctl status | restart-when-idle | cancel'); process.exitCode = 2; return; }
  for (let attempt = 0; ; attempt++) {
    const c = new KeeperClient({ spawn: false, watch: true });
    try {
      const r = what === 'status' ? await c.call('status')
        : await c.call('restartWhenIdle', undefined, { on: what === 'restart-when-idle' });
      console.log(JSON.stringify(r, null, 2));
      return;
    } catch (e) {
      const msg = e instanceof Error ? e.message : String(e);
      const adopt = keeperValue(msg);
      if (adopt && attempt < 2 && process.env[ENV_OF[adopt.key]] !== adopt.value) {
        console.log(`the running keeper was started with ${ENV_OF[adopt.key]}=${adopt.value} (.env.local now says otherwise); speaking to it with its own value. It keeps it until it restarts.`);
        process.env[ENV_OF[adopt.key]] = adopt.value;
        continue;
      }
      console.log(`no keeper answered on ${c.paths.socket}: ${msg}`);
      process.exitCode = 1;
      return;
    } finally {
      c.close();
    }
  }
}
if (process.argv[1] && /keeper-ctl\.ts$/.test(process.argv[1])) void main();
