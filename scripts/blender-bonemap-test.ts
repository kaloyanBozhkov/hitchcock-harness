// npx tsx scripts/blender-bonemap-test.ts
// The bone maps (#13 path C, #34 path D): runs studio/tools/blender/test_bonemap.py with the studio's Python. Every map in
// bonemaps/ loads; the family found from the bone names (meshy from the captured Meshy armature, a Mixamo-named map with
// and without its prefix), a renamed or partial rig refused with its closest family and #76's hint, --map forcing one,
// two maps for one rig named, drive, the VRM 0.x and 1.0 humanoid tables, and the legs hung for path C's rest pose. No
// Blender; its test maps and files are removed after.
import { spawnSync } from 'node:child_process';
import path from 'node:path';

const STUDIO = path.resolve('studio');
const TEST = path.join(STUDIO, 'tools', 'blender', 'test_bonemap.py');

async function main(): Promise<void> {
  const { pythonBin } = await import('../src/server/config');
  const r = spawnSync(pythonBin(), [TEST, '-v'], { cwd: STUDIO, env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' }, encoding: 'utf8' });
  const out = `${r.stdout ?? ''}${r.stderr ?? ''}`;
  // unittest -v: "test_x (__main__.Case.test_x) ... ok", one line a case
  for (const m of out.matchAll(/^(test_\S+) \(.*?\) \.\.\. (.+)$/gm)) console.log(`${m[2] === 'ok' ? 'ok' : 'FAIL'} · ${m[1]}`);
  if (r.status !== 0) {
    console.log(out.slice(-4000));
    throw new Error(`test_bonemap.py failed (exit ${r.status})`);
  }
  console.log(`\n${/Ran \d+ tests?/.exec(out)?.[0] ?? ''}: test_bonemap.py passed`);
}

main().catch((e: unknown) => {
  console.error(e);
  process.exit(1);
});
