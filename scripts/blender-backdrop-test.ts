// npx tsx scripts/blender-backdrop-test.ts
// The background behind a talking character (#16): runs the studio's studio/tools/previz/test_backdrop.py,
// studio/tools/blender/test_photo.py and test_place.py with the studio's Python. The plane fills the frame of every shot, a shot past its edge
// and a picture too small are refused by name, the key light follows the picture's bright side; the owner's phone photo
// becomes a clean upright copy and is itself never changed; the example places run in both styles and ratios. And
// test_places.py: a real room's seats and marks, what stands in a shot's way, and that a scene never runs a film's own set.py. No Blender, no network, no money.
import { spawnSync } from 'node:child_process';
import path from 'node:path';

const STUDIO = path.resolve('studio');
const TESTS = ['previz/test_backdrop.py', 'blender/test_photo.py', 'blender/test_place.py', 'previz/test_places.py'];

async function main(): Promise<void> {
  const { pythonBin } = await import('../src/server/config');
  for (const name of TESTS) {
    const r = spawnSync(pythonBin(), [path.join(STUDIO, 'tools', name), '-v'], { cwd: STUDIO, env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' }, encoding: 'utf8' });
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
