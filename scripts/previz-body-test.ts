// npx tsx scripts/previz-body-test.ts
// A figure's proportions (#14), its beauty run (#17) and its acting while it talks (#19) in the previz kit: runs the
// studio's studio/tools/previz/test_body.py, test_cast.py, test_beauty.py, test_faces.py, test_trails.py, test_talk.py, test_precheck.py, test_nametag.py, test_looks.py, test_cheer.py and test_phone.py with
// the studio's Python. test_body: the mannequin keeps today's numbers exactly, the spike's three landmark fits, the fit of
// the mannequin's own bones within 2 %, metres and body units round-trip, map() and every hand preset inside reach, and the
// helpers' sums. test_cast: which body a figure gets (the script's, the pinned model's, the mannequin's), the pins it
// cannot follow, the height WARN and an external rig refused, on tiny films under the studio's scratch.nosync/, removed after.
// test_speech: the camera that follows the speech: when it moves, on which word, and what a closer view may show (#179).
// test_talk: a line's stresses and pauses, the gestures on them, one seed one performance, the hands clear of the body.
// test_beauty: a beauty run's command line, its numbers, what grey it refuses, its record and its mp4 (#17).
// test_style_look: the look's rules: no style key passed over, what is refused, the light's levels, the whites (#17).
// test_precheck: a shot's size by its name, an adult's and one with a big head (#182).
// test_nametag: where a name stands over a head, how small it gets, and when it is left out (#190).
// test_looks: everybody turns to one: who starts when, how far a head and the shoulders go, the eyes on the point (#275).
// test_cheer: confetti that is before no face, in no shot, and comes to lie on the floor (#275).
// test_phone: a phone in the hand: its shape, one hand or both, clear of the body and the face, the screen to the lens (#275).
// test_faces: which mouth shape a frame shows and for how long, where the blinks go, and speech without its cues refused (#22).
import { spawnSync } from 'node:child_process';
import path from 'node:path';

const STUDIO = path.resolve('studio');
const TESTS = ['test_body.py', 'test_cast.py', 'test_beauty.py', 'test_faces.py', 'test_trails.py', 'test_talk.py', 'test_style_look.py', 'test_precheck.py', 'test_speech.py', 'test_nametag.py', 'test_looks.py', 'test_cheer.py', 'test_phone.py'];

async function main(): Promise<void> {
  const { pythonBin } = await import('../src/server/config');
  for (const name of TESTS) {
    const r = spawnSync(pythonBin(), [path.join(STUDIO, 'tools', 'previz', name), '-v'], { cwd: STUDIO, env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' }, encoding: 'utf8' });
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
