// npx tsx scripts/blender-build-guide-test.ts
// The measures a character is built to by hand (#36, recipes/model.md): runs the studio's
// studio/tools/blender/test_build_guide.py with the studio's Python (it needs numpy). The joints are kit/body.py's at the
// style's head size, a figure made of the guide's parts is measured to them by the import's own code, the eyes and the
// mouth zone lie on the face, and --json is a Python literal with the text's numbers. No Blender, no files.
import { spawnSync } from 'node:child_process';
import path from 'node:path';

const STUDIO = path.resolve('studio');
const TEST = path.join(STUDIO, 'tools', 'blender', 'test_build_guide.py');

async function main(): Promise<void> {
  const { pythonBin } = await import('../src/server/config');
  const r = spawnSync(pythonBin(), [TEST, '-v'], { cwd: STUDIO, env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' }, encoding: 'utf8' });
  const out = `${r.stdout ?? ''}${r.stderr ?? ''}`;
  // unittest -v: "test_x (__main__.Case.test_x) ... ok", one line a case
  for (const m of out.matchAll(/^(test_\S+) \(.*?\) \.\.\. (.+)$/gm)) console.log(`${m[2] === 'ok' ? 'ok' : 'FAIL'} · ${m[1]}`);
  if (r.status !== 0) {
    console.log(out.slice(-4000));
    throw new Error(`test_build_guide.py failed (exit ${r.status})`);
  }
  console.log(`\n${/Ran \d+ tests?/.exec(out)?.[0] ?? ''}: test_build_guide.py passed`);
}

main().catch((e: unknown) => {
  console.error(e);
  process.exit(1);
});
