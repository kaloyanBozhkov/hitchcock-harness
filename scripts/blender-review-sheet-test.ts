// npx tsx scripts/blender-review-sheet-test.ts
// A library model version's review sheet (#37): runs the studio's studio/tools/blender/test_review_sheet.py with the studio's
// Python (it needs numpy). The index and the stats of a rigged version with its face, one not rigged yet, an own rig and a
// prop; the gates' numbers and states; and the rules of review/: a re-run replaces it and nothing else, a version handed in
// (before or while it renders) is never written to, a failed run leaves the old sheet. No Blender and no ffmpeg: the
// turntable is a stand-in. Its library lives under the studio's scratch.nosync/ and is removed after.
import { spawnSync } from 'node:child_process';
import path from 'node:path';

const STUDIO = path.resolve('studio');
const TEST = path.join(STUDIO, 'tools', 'blender', 'test_review_sheet.py');

async function main(): Promise<void> {
  const { pythonBin } = await import('../src/server/config');
  const r = spawnSync(pythonBin(), [TEST, '-v'], { cwd: STUDIO, env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' }, encoding: 'utf8' });
  const out = `${r.stdout ?? ''}${r.stderr ?? ''}`;
  // unittest -v: "test_x (__main__.Case.test_x) ... ok", one line a case
  for (const m of out.matchAll(/^(test_\S+) \(.*?\) \.\.\. (.+)$/gm)) console.log(`${m[2] === 'ok' ? 'ok' : 'FAIL'} · ${m[1]}`);
  if (r.status !== 0) {
    console.log(out.slice(-4000));
    throw new Error(`test_review_sheet.py failed (exit ${r.status})`);
  }
  console.log(`\n${/Ran \d+ tests?/.exec(out)?.[0] ?? ''}: test_review_sheet.py passed`);
}

main().catch((e: unknown) => {
  console.error(e);
  process.exit(1);
});
