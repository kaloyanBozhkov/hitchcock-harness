// npx tsx scripts/blender-moments-test.ts
// Moments, things that worked and can be used again: runs the studio's studio/tools/blender/test_moment.py with the studio's Python. The shipped
// cards against the kit's code, the searches that the tool and the app's page answer alike, what is wrong with a card, and cutting a clip
// (needs ffmpeg). No Blender.
import { spawnSync } from 'node:child_process';
import path from 'node:path';

const STUDIO = path.resolve('studio');

async function main(): Promise<void> {
  const { ffmpegBin, pythonBin } = await import('../src/server/config');
  const env = { ...process.env, PYTHONDONTWRITEBYTECODE: '1', HARNESS_FFMPEG: ffmpegBin() };
  const r = spawnSync(pythonBin(), [path.join(STUDIO, 'tools', 'blender', 'test_moment.py'), '-v'], { cwd: STUDIO, env, encoding: 'utf8' });
  const out = `${r.stdout ?? ''}${r.stderr ?? ''}`;
  // unittest -v: "test_x (__main__.Case.test_x) ... ok"; a case with a docstring says it on a line of its own
  for (const m of out.matchAll(/^(test_\S+) \([^)]*\)[^]*?\.\.\. (.+)$/gm)) console.log(`${m[2] === 'ok' ? 'ok' : 'FAIL'} · ${m[1]}`);
  if (r.status !== 0) {
    console.log(out.slice(-4000));
    throw new Error(`test_moment.py failed (exit ${r.status})`);
  }
  console.log(`\n${/Ran \d+ tests?/.exec(out)?.[0] ?? ''}: test_moment.py passed`);
}

main().catch((e: unknown) => {
  console.error(e);
  process.exit(1);
});
