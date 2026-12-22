// npx tsx scripts/blender-meshfit-test.ts
// The numpy core of a model's import (#10): runs the studio's studio/tools/blender/test_meshfit.py with the studio's
// Python (it needs numpy). Box figures built with numpy (a T-pose in blocky and chibi proportions; lying, sideways and
// back to front; a symmetric blob; arms down): which way is up and which way they face, "facing unsure" on the blob, the
// landmarks and the head base within 1 cm of the joints they were built with, the arm line's angle within 2 degrees, and
// an arms-down figure refused. Rig path A (#11): path A's zones on a blocky voxel mesh (the whole head box on the head),
// loose pieces whole or cut, and the tear metrics at 0 on a rigid pose and positive on each hand-made fault. No Blender,
// no files.
import { spawnSync } from 'node:child_process';
import path from 'node:path';

const STUDIO = path.resolve('studio');
const TEST = path.join(STUDIO, 'tools', 'blender', 'test_meshfit.py');

async function main(): Promise<void> {
  const { pythonBin } = await import('../src/server/config');
  const r = spawnSync(pythonBin(), [TEST, '-v'], { cwd: STUDIO, env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' }, encoding: 'utf8' });
  const out = `${r.stdout ?? ''}${r.stderr ?? ''}`;
  // unittest -v: "test_x (__main__.Case.test_x) ... ok", one line a case
  for (const m of out.matchAll(/^(test_\S+) \(.*?\) \.\.\. (.+)$/gm)) console.log(`${m[2] === 'ok' ? 'ok' : 'FAIL'} · ${m[1]}`);
  if (r.status !== 0) {
    console.log(out.slice(-4000));
    throw new Error(`test_meshfit.py failed (exit ${r.status})`);
  }
  console.log(`\n${/Ran \d+ tests?/.exec(out)?.[0] ?? ''}: test_meshfit.py passed`);
}

main().catch((e: unknown) => {
  console.error(e);
  process.exit(1);
});
