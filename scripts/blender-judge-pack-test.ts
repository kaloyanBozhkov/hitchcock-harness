// npx tsx scripts/blender-judge-pack-test.ts
// The pictures the judge of a finished Blender take looks at (#155): runs the studio's studio/tools/blender/test_judge_pack.py
// with the studio's Python. On tiny made-up clips it checks that every tile is the frame it says, that every frame of every
// line is there with its cue and its word, that the shots are the scene's own, that a still stretch is found, the token limit,
// and that a take with less beside it says what is missing. Needs ffmpeg; its films live under the studio's scratch.nosync/
// and are removed after.
import { spawnSync } from 'node:child_process';
import path from 'node:path';

const STUDIO = path.resolve('studio');
const TEST = path.join(STUDIO, 'tools', 'blender', 'test_judge_pack.py');

async function main(): Promise<void> {
  const { pythonBin } = await import('../src/server/config');
  const r = spawnSync(pythonBin(), [TEST, '-v'], { cwd: STUDIO, env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' }, encoding: 'utf8' });
  const out = `${r.stdout ?? ''}${r.stderr ?? ''}`;
  // unittest -v: "test_x (__main__.Case.test_x) ... ok", one line a case
  for (const m of out.matchAll(/^(test_\S+) \(.*?\) \.\.\. (.+)$/gm)) console.log(`${m[2] === 'ok' ? 'ok' : 'FAIL'} · ${m[1]}`);
  if (r.status !== 0) {
    console.log(out.slice(-4000));
    throw new Error(`test_judge_pack.py failed (exit ${r.status})`);
  }
  console.log(`\n${/Ran \d+ tests?/.exec(out)?.[0] ?? ''}: test_judge_pack.py passed`);
}

main().catch((e: unknown) => {
  console.error(e);
  process.exit(1);
});
