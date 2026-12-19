// npm run take-cut:test
// The cuts inside an arriving take (src/server/edit/cutEngine.ts, the engine every new take is cut by), on small takes
// ffmpeg draws in the system's temp folder (nothing real is read, nothing is left behind):
//   - a take of four unlike shots: every cut found on its exact frame, nothing else;
//   - a take of one shot: no cut;
//   - one shot moving smoothly (a pan over a test card): no cut;
//   - a hard cut to a darker copy of the same picture: found;
//   - the answer's contract: seconds, never 0, never in the last 0.2 s, in order; the same as cutsFromMeasures' times;
//   - an unreadable file: undefined, never a throw.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { cutsFromMeasures, DEFAULTS, measureTake, readTakeCutsNew } from '../src/server/edit/cutEngine';

const FFMPEG = process.env.HARNESS_FFMPEG || 'ffmpeg';
const FPS = 24;
const root = mkdtempSync(path.join(os.tmpdir(), 'take-cut-test-'));
let n = 0;
const ok = (c: unknown, what: string) => { n++; assert.ok(c, what); console.log(`ok · ${what}`); };

/** A take of shots one after the other: each [lavfi source, seconds]; hard cuts between them. */
function draw(name: string, shots: [string, number][]): string {
  const f = path.join(root, `${name}.mp4`);
  execFileSync(FFMPEG, ['-v', 'error', '-y', ...shots.flatMap(([src, d]) => ['-f', 'lavfi', '-i', `${src}=s=192x108:r=${FPS}:d=${d}`]),
    '-filter_complex', `${shots.map((_, i) => `[${i}]`).join('')}concat=n=${shots.length}:v=1:a=0[v]`, '-map', '[v]',
    '-pix_fmt', 'yuv420p', '-c:v', 'libx264', '-preset', 'ultrafast', '-g', '1', f]);
  return f;
}
const frames = (ts: number[] | undefined) => (ts ?? []).map((t) => Math.round(t * FPS));

(async () => {
  try {
    // four unlike shots: cuts at 2 s, 3.5 s and 6 s (frames 48, 84, 144)
    const four = draw('four', [['testsrc', 2], ['smptebars', 1.5], ['rgbtestsrc', 2.5], ['testsrc2', 2]]);
    const got = await readTakeCutsNew(four, undefined, 8);
    assert.deepEqual(frames(got), [48, 84, 144], `four shots: ${JSON.stringify(got)}`);
    ok(true, 'four unlike shots: each cut on its exact frame, nothing else');
    ok(got!.every((t, i) => t > 0 && t < 8 - 0.2 && (i === 0 || t > got![i - 1])), 'the answer: seconds, in order, never 0, never in the last 0.2 s');
    const m = await measureTake(four);
    ok(!!m, 'the measures are read');
    const times = cutsFromMeasures(m!, undefined, DEFAULTS).times.filter((t) => t > 0);
    ok(JSON.stringify(frames(times)) === JSON.stringify([48, 84, 144]), 'cutsFromMeasures, pure on the measures, says the same');

    // one shot alone
    const one = draw('one', [['testsrc2', 4]]);
    ok(JSON.stringify(await readTakeCutsNew(one, undefined, 4)) === '[]', 'one shot: no cut');

    // a pan over one picture (no cut, the picture moving every frame)
    const pan = path.join(root, 'pan.mp4');
    execFileSync(FFMPEG, ['-v', 'error', '-y', '-f', 'lavfi', '-i', `testsrc2=s=384x216:r=${FPS}:d=4`, '-vf', `crop=192:108:t*40:t*20`,
      '-pix_fmt', 'yuv420p', '-c:v', 'libx264', '-preset', 'ultrafast', '-g', '1', pan]);
    ok(JSON.stringify(await readTakeCutsNew(pan, undefined, 4)) === '[]', 'a smooth pan: no cut');

    // a hard cut to a darker copy of the same picture
    const dark = draw('dark', [['smptebars', 2], ['smptebars', 2]]);
    const dark2 = path.join(root, 'dark2.mp4');
    execFileSync(FFMPEG, ['-v', 'error', '-y', '-i', dark, '-vf', `eq=brightness='if(gte(t,2),-0.45,0)':eval=frame`, '-pix_fmt', 'yuv420p', '-c:v', 'libx264', '-preset', 'ultrafast', '-g', '1', dark2]);
    const dk = await readTakeCutsNew(dark2, undefined, 4);
    ok(frames(dk).length === 1 && Math.abs(frames(dk)[0] - 48) <= 1, `a cut to a darker copy of the picture: found (${JSON.stringify(dk)})`);

    // a file that is not a video
    const bad = path.join(root, 'bad.mp4');
    writeFileSync(bad, 'not a video');
    ok((await readTakeCutsNew(bad, undefined, 4)) === undefined, 'an unreadable file: undefined, no throw');

    console.log(`take-cut-test: ${n} checks passed`);
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
})().catch((e) => { console.error(e); rmSync(root, { recursive: true, force: true }); process.exit(1); });
