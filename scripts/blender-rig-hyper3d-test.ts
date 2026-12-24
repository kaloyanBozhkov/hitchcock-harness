// npx tsx scripts/blender-rig-hyper3d-test.ts
// An own rig's paid rig, Hyper3D on fal (#76, story 76e): runs studio/tools/blender/test_rig_hyper3d.py with the
// studio's Python. Hyper3D's stock clips listed (free), a version's rig quoted with the catalogue's pinned defaults on a
// card that asks (or is covered), the cap with the film's open quotes, the refusals, the run into model/source/ with its
// receipt, spend row and import command, rig.paid and the provenance from the receipt, a failed job leaving no version,
// no key. Every fal call goes to the stand-in (studio/tools/fal/standin.py) on 127.0.0.1 with a fake key; never fal, no
// Blender. Its films are removed after.
import { spawnSync } from 'node:child_process';
import path from 'node:path';

const STUDIO = path.resolve('studio');
const TEST = path.join(STUDIO, 'tools', 'blender', 'test_rig_hyper3d.py');

async function main(): Promise<void> {
  const { pythonBin } = await import('../src/server/config');
  const r = spawnSync(pythonBin(), [TEST, '-v'], { cwd: STUDIO, env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' }, encoding: 'utf8' });
  const out = `${r.stdout ?? ''}${r.stderr ?? ''}`;
  // unittest -v: "test_x (__main__.Case.test_x) ... ok", one line a case
  for (const m of out.matchAll(/^(test_\S+) \(.*?\) \.\.\. (.+)$/gm)) console.log(`${m[2] === 'ok' ? 'ok' : 'FAIL'} · ${m[1]}`);
  if (r.status !== 0) {
    console.log(out.slice(-4000));
    throw new Error(`test_rig_hyper3d.py failed (exit ${r.status})`);
  }
  console.log(`\n${/Ran \d+ tests?/.exec(out)?.[0] ?? ''}: test_rig_hyper3d.py passed`);
}

main().catch((e: unknown) => {
  console.error(e);
  process.exit(1);
});
