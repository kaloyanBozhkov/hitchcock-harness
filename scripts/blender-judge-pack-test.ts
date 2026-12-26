// npx tsx scripts/blender-judge-pack-test.ts
// The pictures the judge of a finished Blender take looks at (#155): runs the studio's studio/tools/blender/test_judge_pack.py
// with the studio's Python. On tiny made-up clips it checks that every tile is the frame it says, that every frame of every
// line is there with its cue and its word, that the shots are the scene's own, that a still stretch is found, the token limit,
// and that a take with less beside it says what is missing. Needs ffmpeg; its films live under the studio's scratch.nosync/
// and are removed after. And the numbers the pack takes from the take's own scene file: test_take_check.py, the parts without Blender. And how the judge is scored on its test clips: test_judge_score.py. And what the user said about a judged take: test_judge_word.py.
import { spawnSync } from 'node:child_process';
import path from 'node:path';

const STUDIO = path.resolve('studio');
const TESTS = ['test_judge_pack.py', 'test_take_check.py', 'test_judge_score.py', 'test_judge_word.py'];

async function main(): Promise<void> {
  const { pythonBin } = await import('../src/server/config');
  for (const name of TESTS) {
    const r = spawnSync(pythonBin(), [path.join(STUDIO, 'tools', 'blender', name), '-v'], { cwd: STUDIO, env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' }, encoding: 'utf8' });
    const out = `${r.stdout ?? ''}${r.stderr ?? ''}`;
    // unittest -v: "test_x (__main__.Case.test_x) ... ok", one line a case
    for (const m of out.matchAll(/^(test_\S+) \(.*?\) \.\.\. (.+)$/gm)) console.log(`${m[2] === 'ok' ? 'ok' : 'FAIL'} · ${m[1]}`);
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
