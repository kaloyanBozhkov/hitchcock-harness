// npx tsx scripts/blender-dialogue-test.ts
// A Blender scene's dialogue track (#20): runs the studio's studio/tools/blender/test_dialogue.py with the studio's Python.
// It places a tiny film's recorded lines at the previz times and checks the track: each line's first word on its t0
// within a frame (24 and 25 fps), overlaps summed, the exact length, a silent scene, matching by id, by words and repeats
// in order, the refusals with nothing written, the warnings, a re-run byte for byte, --from a beauty render's plan and the
// generation folder the previz kit finds. Needs ffmpeg; its films live under the studio's scratch.nosync/ and are removed
// after.
import { spawnSync } from 'node:child_process';
import path from 'node:path';

const STUDIO = path.resolve('studio');
const TEST = path.join(STUDIO, 'tools', 'blender', 'test_dialogue.py');

async function main(): Promise<void> {
  const { pythonBin } = await import('../src/server/config');
  const r = spawnSync(pythonBin(), [TEST, '-v'], { cwd: STUDIO, env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' }, encoding: 'utf8' });
  const out = `${r.stdout ?? ''}${r.stderr ?? ''}`;
  // unittest -v: "test_x (__main__.Case.test_x) ... ok", one line a case
  for (const m of out.matchAll(/^(test_\S+) \(.*?\) \.\.\. (.+)$/gm)) console.log(`${m[2] === 'ok' ? 'ok' : 'FAIL'} · ${m[1]}`);
  if (r.status !== 0) {
    console.log(out.slice(-4000));
    throw new Error(`test_dialogue.py failed (exit ${r.status})`);
  }
  console.log(`\n${/Ran \d+ tests?/.exec(out)?.[0] ?? ''}: test_dialogue.py passed`);
}

main().catch((e: unknown) => {
  console.error(e);
  process.exit(1);
});
