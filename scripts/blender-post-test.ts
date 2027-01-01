// npx tsx scripts/blender-post-test.ts
// Posts, what is ready for Instagram: runs the studio's studio/tools/blender/test_post.py with the studio's Python.
// Every command and refusal, a new file beside the old one, an old rev, and two writers at once. No Blender, no network.
import { spawnSync } from 'node:child_process';
import path from 'node:path';

const STUDIO = path.resolve('studio');

async function main(): Promise<void> {
  const { pythonBin } = await import('../src/server/config');
  const r = spawnSync(pythonBin(), [path.join(STUDIO, 'tools', 'blender', 'test_post.py'), '-v'], { cwd: STUDIO, env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' }, encoding: 'utf8' });
  const out = `${r.stdout ?? ''}${r.stderr ?? ''}`;
  for (const m of out.matchAll(/^(test_\S+) \([^)]*\)[^]*?\.\.\. (.+)$/gm)) console.log(`${m[2] === 'ok' ? 'ok' : 'FAIL'} · ${m[1]}`);
  if (r.status !== 0) {
    console.log(out.slice(-4000));
    throw new Error(`test_post.py failed (exit ${r.status})`);
  }
  console.log(`\n${/Ran \d+ tests?/.exec(out)?.[0] ?? ''}: test_post.py passed`);
}

main().catch((e: unknown) => {
  console.error(e);
  process.exit(1);
});
