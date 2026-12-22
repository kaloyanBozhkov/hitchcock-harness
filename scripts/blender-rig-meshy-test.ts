// npx tsx scripts/blender-rig-meshy-test.ts
// Rig path D's fal step and bone map (#34): runs studio/tools/blender/test_rig_meshy.py with the studio's Python. A
// version's Meshy rig quoted on a card that asks (or is covered), the cap with the film's open quotes, the refusals, the
// run into model/source/ with its receipt and spend row, Meshy's 503 quoted again once, no key; the meshy bone map against
// the captured Meshy armature, its family check, its joints and their mirroring. Every fal call goes to the stand-in
// (studio/tools/fal/standin.py) on 127.0.0.1 with a fake key; never fal, no Blender. Its films are removed after.
import { spawnSync } from 'node:child_process';
import path from 'node:path';

const STUDIO = path.resolve('studio');
const TEST = path.join(STUDIO, 'tools', 'blender', 'test_rig_meshy.py');

async function main(): Promise<void> {
  const { pythonBin } = await import('../src/server/config');
  const r = spawnSync(pythonBin(), [TEST, '-v'], { cwd: STUDIO, env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' }, encoding: 'utf8' });
  const out = `${r.stdout ?? ''}${r.stderr ?? ''}`;
  // unittest -v: "test_x (__main__.Case.test_x) ... ok", one line a case
  for (const m of out.matchAll(/^(test_\S+) \(.*?\) \.\.\. (.+)$/gm)) console.log(`${m[2] === 'ok' ? 'ok' : 'FAIL'} · ${m[1]}`);
  if (r.status !== 0) {
    console.log(out.slice(-4000));
    throw new Error(`test_rig_meshy.py failed (exit ${r.status})`);
  }
  console.log(`\n${/Ran \d+ tests?/.exec(out)?.[0] ?? ''}: test_rig_meshy.py passed`);
}

main().catch((e: unknown) => {
  console.error(e);
  process.exit(1);
});
