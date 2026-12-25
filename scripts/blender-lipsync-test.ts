// npx tsx scripts/blender-lipsync-test.ts
// A Blender scene's mouth cues (#21): runs the studio's studio/tools/blender/test_lipsync.py with the studio's Python. It
// makes tiny films of made-up lines and checks the cue files: cues that cover the scene without a gap or an overlap, the
// mouth shut outside the line's sound and in its pauses, the loudness route, the Rhubarb route with a stand-in program, the
// fall back without one, breaths and noise, the refusals with nothing written and a second run byte for byte. Needs numpy
// and ffmpeg, never Rhubarb or the Mac's job runner; its films live under the studio's scratch.nosync/ and are removed after.
import { spawnSync } from 'node:child_process';
import path from 'node:path';

const STUDIO = path.resolve('studio');
const TEST = path.join(STUDIO, 'tools', 'blender', 'test_lipsync.py');

async function main(): Promise<void> {
  const { pythonBin } = await import('../src/server/config');
  const r = spawnSync(pythonBin(), [TEST, '-v'], { cwd: STUDIO, env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' }, encoding: 'utf8' });
  const out = `${r.stdout ?? ''}${r.stderr ?? ''}`;
  // unittest -v: "test_x (__main__.Case.test_x) ... ok", one line a case
  for (const m of out.matchAll(/^(test_\S+) \(.*?\) \.\.\. (.+)$/gm)) console.log(`${m[2] === 'ok' ? 'ok' : 'FAIL'} · ${m[1]}`);
  if (r.status !== 0) {
    console.log(out.slice(-4000));
    throw new Error(`test_lipsync.py failed (exit ${r.status})`);
  }
  console.log(`\n${/Ran \d+ tests?/.exec(out)?.[0] ?? ''}: test_lipsync.py passed`);
}

main().catch((e: unknown) => {
  console.error(e);
  process.exit(1);
});
