// npx tsx scripts/blender-face-test.ts
// A model's face (#15): runs the studio's studio/tools/blender/test_face.py with the studio's Python (it needs numpy).
// The features on synthetic face maps (two eyes and a mouth, a mouth off the centre line, cheeks and brows that come in
// pairs, a band too wide to be a mouth, a blank face, noise), the mouth images (pixel and smooth art, the X cue's first,
// the backing opaque or feathered, an owner's image over it), the card that hugs the face without any relief poking
// through, the refusals, and the widened face schema model.py checks. No Blender, no files.
import { spawnSync } from 'node:child_process';
import path from 'node:path';

const STUDIO = path.resolve('studio');
const TEST = path.join(STUDIO, 'tools', 'blender', 'test_face.py');

async function main(): Promise<void> {
  const { pythonBin } = await import('../src/server/config');
  const r = spawnSync(pythonBin(), [TEST, '-v'], { cwd: STUDIO, env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' }, encoding: 'utf8' });
  const out = `${r.stdout ?? ''}${r.stderr ?? ''}`;
  // unittest -v: "test_x (__main__.Case.test_x) ... ok", one line a case
  for (const m of out.matchAll(/^(test_\S+) \(.*?\) \.\.\. (.+)$/gm)) console.log(`${m[2] === 'ok' ? 'ok' : 'FAIL'} · ${m[1]}`);
  if (r.status !== 0) {
    console.log(out.slice(-4000));
    throw new Error(`test_face.py failed (exit ${r.status})`);
  }
  console.log(`\n${/Ran \d+ tests?/.exec(out)?.[0] ?? ''}: test_face.py passed`);
}

main().catch((e: unknown) => {
  console.error(e);
  process.exit(1);
});
