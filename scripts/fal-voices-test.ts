// npx tsx scripts/fal-voices-test.ts
// A Blender film's voices on fal.ai (#40): runs the studio's studio/tools/voices/test_fal_tts.py with the studio's Python.
// It quotes and runs voice candidates, a clone and every line still to speak against the fal stand-in (never fal, with a
// fake key), checks record.py builds the lines and the table read from those takes, and that a Higgsfield film's voices
// stage prints and writes what it did before (fixtures/higgsfield-voices). Needs ffmpeg; its films live under the
// studio's scratch.nosync/ and are removed after.
import { spawnSync } from 'node:child_process';
import path from 'node:path';

const STUDIO = path.resolve('studio');
const TEST = path.join(STUDIO, 'tools', 'voices', 'test_fal_tts.py');

async function main(): Promise<void> {
  const { pythonBin } = await import('../src/server/config');
  const env: NodeJS.ProcessEnv = { ...process.env, PYTHONDONTWRITEBYTECODE: '1' };
  for (const k of Object.keys(env)) if (k === 'FAL_KEY' || k.startsWith('HARNESS_FAL_')) delete env[k];
  const r = spawnSync(pythonBin(), [TEST, '-v'], { cwd: STUDIO, env, encoding: 'utf8' });
  const out = `${r.stdout ?? ''}${r.stderr ?? ''}`;
  // unittest -v: "test_x (__main__.Case.test_x) ... ok", one line a case
  for (const m of out.matchAll(/^(test_\S+) \(.*?\) \.\.\. (.+)$/gm)) console.log(`${m[2] === 'ok' ? 'ok' : 'FAIL'} · ${m[1]}`);
  if (r.status !== 0) {
    console.log(out.slice(-4000));
    throw new Error(`test_fal_tts.py failed (exit ${r.status})`);
  }
  console.log(`\n${/Ran \d+ tests?/.exec(out)?.[0] ?? ''}: test_fal_tts.py passed`);
}

main().catch((e: unknown) => {
  console.error(e);
  process.exit(1);
});
