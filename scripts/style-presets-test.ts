// npx tsx scripts/style-presets-test.ts
// The Blender styles (studio/styles/, studio/tools/blender/style.py and prompt.py, the template
// studio/templates/blender/style.json): the shipped styles and the template pass the check, list names blocky and cute
// v1, a broken style is refused with every problem named, and prompt.py gives the modelling prompt word for word. Runs
// the studio's tools with its Python (it fails when there is none) and HARNESS_LIBRARY set to an empty temp folder, so
// the owner's own styles are never read; the temp folder is deleted after.
import { spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { pythonBin } from '../src/server/config';

const root = mkdtempSync(path.join(os.tmpdir(), 'style-presets-test-'));
const LIBRARY = path.join(root, 'library');
// set before pythonBin reads .env.local, which never overrides what is set
process.env.HARNESS_LIBRARY = LIBRARY;
const STUDIO = path.resolve('studio');
const STYLE = path.join(STUDIO, 'tools', 'blender', 'style.py');
const PROMPT = path.join(STUDIO, 'tools', 'blender', 'prompt.py');

let checks = 0;
function check(what: string, ok: boolean, got?: unknown): void {
  checks++;
  if (!ok) { console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got).slice(0, 600)}`}`); throw new Error(`failed: ${what}`); }
  console.log(`ok · ${what}`);
}

const py = pythonBin();
/** A studio tool's exit code and output, run from the studio folder as its docstring says. */
function run(...args: string[]): { code: number | null; out: string; err: string } {
  const r = spawnSync(py, args, { cwd: STUDIO, encoding: 'utf8', env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' } });
  if (r.error) throw new Error(`${path.basename(args[0])} did not run with ${py} (the studio's Python: HARNESS_PYTHON, studio/.venv or python3 on the PATH): ${r.error.message}`);
  return { code: r.status, out: r.stdout, err: r.stderr };
}

function main(): void {
  mkdirSync(LIBRARY, { recursive: true });

  console.log('\n== the shipped styles and the template pass the check');
  for (const [what, ref, said] of [['blocky', 'blocky', 'ok: blocky v4 (styles/blocky/style.json)'], ['cute', 'cute', 'ok: cute v4 (styles/cute/style.json)'],
    ['the template', path.join(STUDIO, 'templates', 'blender', 'style.json'), 'ok: my-style v1 (templates/blender/style.json)']] as const) {
    const r = run(STYLE, 'check', ref);
    check(`check ${what}: ok, exit 0`, r.code === 0 && r.out === `${said}\n`, r);
  }

  console.log('\n== list');
  const listed = run(STYLE, 'list', '--json');
  const styles = JSON.parse(listed.out) as { id: string; version: number; source: string; problems: string[] }[];
  check('list --json: blocky v4 and cute v4, shipped, no problems', listed.code === 0
    && JSON.stringify(styles.map((s) => [s.id, s.version, s.source, s.problems.length])) === JSON.stringify([['blocky', 4, 'shipped', 0], ['cute', 4, 'shipped', 0]]), styles);

  console.log('\n== a broken style');
  const broken = path.join(root, 'broken', 'style.json');
  mkdirSync(path.dirname(broken), { recursive: true });
  writeFileSync(broken, JSON.stringify({ id: 'broken', version: 1, name: 'Broken', materials: { outline: { width: 2 } }, lighting: { key_power: '3' } }));
  const bad = run(STYLE, 'check', broken);
  check('check exits 1 and names materials.outline.width and lighting.key_power, one line each', bad.code === 1
    && bad.out === `${broken}: materials.outline.width: not a style key (outline has on, width_px, color, uneven, redraw, of_height, fold)\n${broken}: lighting.key_power: a number from 0.1 to 10 (got "3")\n`, bad);

  console.log('\n== prompt.py');
  const baker = run(PROMPT, 'blocky', 'a grumpy baker in an apron');
  check('blocky, "a grumpy baker in an apron": the prompt and the avoid line, word for word', baker.code === 0 && baker.out ===
    'prompt: low-poly blocky voxel style, pixel-art textures, a grumpy baker in an apron, cube head, rectangular box limbs, T-pose, full body, plain background, game asset\n'
    + 'avoid: realistic, photoreal, smooth skin, rounded shapes, detailed fingers\n', baker);
  console.log(`\nstyle-presets · ${checks} checks passed`);
}

try { main(); } catch (e) { console.error(e); process.exitCode = 1; } finally { rmSync(root, { recursive: true, force: true }); }
