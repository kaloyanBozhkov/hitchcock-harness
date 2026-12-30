// npx tsx scripts/fal-voices-test.ts
// A person's own recordings (#156): test_own_voice.py runs first: a recording's lines found and built at their natural speed,
// other words never used, and where a recording's words start (#147). Whisper never runs: the words are given.
// The standard edit of a recording (#225): test_polish.py, on a voice and rooms made there.
// A character's lines in another voice, made on this Mac (#223): test_voice_box.py, with a stand-in for the voice changer.
// The record page's list (#218): test_record_page.py, the lines of spec.py in the scenes of script.md.
// Whisper's own words, and a last frame it can't time: tools/stt/test_whisper_words.py.
// A talk's folder and link (#246): test_talk.py.
// The film's lines that are out of a talk (#253): test_talk_lines.py.
// A Blender film's voices on fal.ai (#40): runs the studio's studio/tools/voices/test_fal_tts.py with the studio's Python.
// It quotes and runs voice candidates, a clone and every line still to speak against the fal stand-in (never fal, with a
// fake key), checks record.py builds the lines and the table read from those takes, and that a Higgsfield film's voices
// stage prints and writes what it did before (fixtures/higgsfield-voices). Needs ffmpeg; its films live under the
// studio's scratch.nosync/ and are removed after.
import { spawnSync } from 'node:child_process';
import path from 'node:path';

const STUDIO = path.resolve('studio');
const TESTS = ['test_own_voice.py', 'test_polish.py', 'test_voice_box.py', 'test_record_page.py', 'test_talk.py', 'test_talk_lines.py', 'test_fal_tts.py'].map((f) => path.join(STUDIO, 'tools', 'voices', f)).concat(path.join(STUDIO, 'tools', 'stt', 'test_whisper_words.py'));

async function main(): Promise<void> {
  const { pythonBin } = await import('../src/server/config');
  const { VOICES_LINE } = await import('../src/lib/video');
  const env: NodeJS.ProcessEnv = { ...process.env, PYTHONDONTWRITEBYTECODE: '1' };
  for (const k of Object.keys(env)) if (k === 'FAL_KEY' || k.startsWith('HARNESS_FAL_')) delete env[k];
  for (const test of TESTS) {
    const r = spawnSync(pythonBin(), [test, '-v'], { cwd: STUDIO, env, encoding: 'utf8' });
    const out = `${r.stdout ?? ''}${r.stderr ?? ''}`;
    // unittest -v: "test_x (__main__.Case.test_x) ... ok", one line a case; what Python warns of meanwhile stands before the "ok"
    for (const [, name, rest] of out.matchAll(/^(test_\S+) \(.*?\) \.\.\. ([^]*?)(?=^test_\S+ \(|^={20}|^-{20}|(?![^]))/gm)) console.log(`${/(?:^|\n)(?:ok|skipped .*|expected failure)\s*$/.test(rest) ? 'ok' : 'FAIL'} · ${name}`);
    if (r.status !== 0) {
      console.log(out.slice(-4000));
      throw new Error(`${path.basename(test)} failed (exit ${r.status})`);
    }
    console.log(`\n${/Ran \d+ tests?/.exec(out)?.[0] ?? ''}: ${path.basename(test)} passed`);
  }
  // the Voices line: the studio's and the app's, character for character
  const py = spawnSync(pythonBin(), ['-c', 'import sys; sys.path.insert(0, sys.argv[1]); import fal_tts; print(fal_tts.VOICES_LINE.pattern)', path.dirname(TESTS[0])], { cwd: STUDIO, env, encoding: 'utf8' });
  if (py.stdout.trim() !== VOICES_LINE) throw new Error(`the Voices line differs: studio ${py.stdout.trim() || py.stderr} · app ${VOICES_LINE}`);
  console.log('ok · the Voices line is the same in fal_tts.py and lib/video.ts');
}

main().catch((e: unknown) => {
  console.error(e);
  process.exit(1);
});
