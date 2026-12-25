// npx tsx scripts/blender-take-test.ts
// One command for a Blender take (#24): runs the studio's studio/tools/blender/test_take.py with the studio's Python. On a
// tiny film and a stand-in Blender it makes a whole take (its clip, sound, records, card and spend row at 0 credits) and the
// next one, and checks what is refused before a render, that a run refused, stopped, killed or run twice at once never
// leaves the app waiting or a half-made clip, that a failed landing is done by the next run, the quote and the quick look.
// Needs ffmpeg; its films live under the studio's scratch.nosync/ and are removed after.
import { spawnSync } from 'node:child_process';
import path from 'node:path';

const STUDIO = path.resolve('studio');
const TEST = path.join(STUDIO, 'tools', 'blender', 'test_take.py');

async function main(): Promise<void> {
  const { pythonBin } = await import('../src/server/config');
  const r = spawnSync(pythonBin(), [TEST, '-v'], { cwd: STUDIO, env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' }, encoding: 'utf8' });
  const out = `${r.stdout ?? ''}${r.stderr ?? ''}`;
  // unittest -v: "test_x (__main__.Case.test_x) ... ok", one line a case
  for (const m of out.matchAll(/^(test_\S+) \(.*?\) \.\.\. (.+)$/gm)) console.log(`${m[2] === 'ok' ? 'ok' : 'FAIL'} · ${m[1]}`);
  if (r.status !== 0) {
    console.log(out.slice(-4000));
    throw new Error(`test_take.py failed (exit ${r.status})`);
  }
  console.log(`\n${/Ran \d+ tests?/.exec(out)?.[0] ?? ''}: test_take.py passed`);
}

main().catch((e: unknown) => {
  console.error(e);
  process.exit(1);
});
