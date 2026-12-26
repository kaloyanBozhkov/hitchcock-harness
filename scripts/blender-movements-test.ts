// npx tsx scripts/blender-movements-test.ts
// Movements by name (#175): runs the studio's studio/tools/blender/test_movement.py (the file and its check, the shipped ones,
// a film's own copy), test_movement_check.py (the answer the check gives for a body) and studio/tools/previz/test_movements.py (one played on the mannequin and the two bakers: no jump, no hand
// in the head or the body, both sides, a cube arm straight, the loop) with the studio's Python. No Blender.
import { spawnSync } from 'node:child_process';
import path from 'node:path';

const STUDIO = path.resolve('studio');
const TESTS = [['blender', 'test_movement.py'], ['blender', 'test_movement_check.py'], ['previz', 'test_movements.py']];

async function main(): Promise<void> {
  const { pythonBin } = await import('../src/server/config');
  for (const [folder, name] of TESTS) {
    const r = spawnSync(pythonBin(), [path.join(STUDIO, 'tools', folder, name), '-v'], { cwd: STUDIO, env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' }, encoding: 'utf8' });
    const out = `${r.stdout ?? ''}${r.stderr ?? ''}`;
    // unittest -v: "test_x (__main__.Case.test_x) ... ok"; a case with a docstring says it on a line of its own
    for (const m of out.matchAll(/^(test_\S+) \([^)]*\)[^]*?\.\.\. (.+)$/gm)) console.log(`${m[2] === 'ok' ? 'ok' : 'FAIL'} · ${m[1]}`);
    if (r.status !== 0) {
      console.log(out.slice(-4000));
      throw new Error(`${name} failed (exit ${r.status})`);
    }
    console.log(`\n${/Ran \d+ tests?/.exec(out)?.[0] ?? ''}: ${name} passed`);
  }
}

main().catch((e: unknown) => {
  console.error(e);
  process.exit(1);
});
