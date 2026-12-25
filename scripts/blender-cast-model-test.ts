// npx tsx scripts/blender-cast-model-test.ts
// Casting a library character into a film (#39): runs the studio's studio/tools/blender/test_cast_model.py with the studio's
// Python: what is copied and renamed, the pin, the picture, the height and the voice; every refusal; a failure, a stop or a
// kill at each step taken back, the film as it was; one cast at a time; the library only read. No Blender: the renaming is a
// stand-in. Its films and library live under the studio's scratch.nosync/ and are removed after.
import { spawnSync } from 'node:child_process';
import path from 'node:path';

const STUDIO = path.resolve('studio');
const TEST = path.join(STUDIO, 'tools', 'blender', 'test_cast_model.py');

async function main(): Promise<void> {
  const { pythonBin } = await import('../src/server/config');
  const r = spawnSync(pythonBin(), [TEST, '-v'], { cwd: STUDIO, env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' }, encoding: 'utf8' });
  const out = `${r.stdout ?? ''}${r.stderr ?? ''}`;
  // unittest -v: "test_x (__main__.Case.test_x) ... ok", with the case's own first line between when it has one
  for (const m of out.matchAll(/^(test_\S+) \(.*?\)(?:\n.*?)? \.\.\. (.+)$/gm)) console.log(`${m[2] === 'ok' ? 'ok' : 'FAIL'} · ${m[1]}`);
  if (r.status !== 0) {
    console.log(out.slice(-4000));
    throw new Error(`test_cast_model.py failed (exit ${r.status})`);
  }
  console.log(`\n${/Ran \d+ tests?/.exec(out)?.[0] ?? ''}: test_cast_model.py passed`);
}

main().catch((e: unknown) => {
  console.error(e);
  process.exit(1);
});
