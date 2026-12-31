// npx tsx scripts/blender-universe-test.ts
// Universes, which page a character, a film and a moment belong to: runs the studio's studio/tools/blender/test_universe.py with the studio's Python.
// Every command and refusal, two writers at once, a film's Project line, and nothing under models/ ever written. No Blender, no network.
import { spawnSync } from 'node:child_process';
import path from 'node:path';

const STUDIO = path.resolve('studio');

async function main(): Promise<void> {
  const { pythonBin } = await import('../src/server/config');
  const r = spawnSync(pythonBin(), [path.join(STUDIO, 'tools', 'blender', 'test_universe.py'), '-v'], { cwd: STUDIO, env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' }, encoding: 'utf8' });
  const out = `${r.stdout ?? ''}${r.stderr ?? ''}`;
  for (const m of out.matchAll(/^(test_\S+) \([^)]*\)[^]*?\.\.\. (.+)$/gm)) console.log(`${m[2] === 'ok' ? 'ok' : 'FAIL'} · ${m[1]}`);
  if (r.status !== 0) {
    console.log(out.slice(-4000));
    throw new Error(`test_universe.py failed (exit ${r.status})`);
  }
  console.log(`\n${/Ran \d+ tests?/.exec(out)?.[0] ?? ''}: test_universe.py passed`);
}

main().catch((e: unknown) => {
  console.error(e);
  process.exit(1);
});
