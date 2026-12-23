// npx tsx scripts/blender-model-test.ts
// The Blender model records (studio/tools/blender/model.py, the templates studio/templates/blender/model.json and
// cast.json): both templates pass the check, a broken record is refused with every problem named, and credits --film
// lists a CC-BY model's credit line and not a CC0 one's. Runs the studio's tool with its Python (it fails when there is
// none) on a tiny film in a temp folder, deleted after.
import { spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { pythonBin } from '../src/server/config';

const root = mkdtempSync(path.join(os.tmpdir(), 'blender-model-test-'));
const STUDIO = path.resolve('studio');
const MODEL = path.join(STUDIO, 'tools', 'blender', 'model.py');

let checks = 0;
function check(what: string, ok: boolean, got?: unknown): void {
  checks++;
  if (!ok) { console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got).slice(0, 600)}`}`); throw new Error(`failed: ${what}`); }
  console.log(`ok · ${what}`);
}

const py = pythonBin();
/** model.py's exit code and output, run from the studio folder as its docstring says. */
function run(...args: string[]): { code: number | null; out: string; err: string } {
  const r = spawnSync(py, [MODEL, ...args], { cwd: STUDIO, encoding: 'utf8', env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' } });
  if (r.error) throw new Error(`model.py did not run with ${py} (the studio's Python: HARNESS_PYTHON, studio/.venv or python3 on the PATH): ${r.error.message}`);
  return { code: r.status, out: r.stdout, err: r.stderr };
}

function put(file: string, data: unknown): string {
  mkdirSync(path.dirname(file), { recursive: true });
  writeFileSync(file, typeof data === 'string' ? data : JSON.stringify(data));
  return file;
}

const RECORD = { name: 'Model', version: 1, made: '2026-12-21', height: 1.7, style: { id: 'blocky', version: 1 } };
const UNLICENSED = { kind: 'asset', source: 'polypizza', id: 'abc', url: 'https://poly.pizza/m/abc', title: 'Baker', author: 'Jo Maker' };
const ASSET = { ...UNLICENSED, licence: 'CC-BY-4.0' };

function main(): void {
  console.log('\n== the templates pass the check');
  for (const [name, said] of [['model.json', 'ok: C01 Anna v1 (templates/blender/model.json)'], ['cast.json', 'ok: cast list, 1 tag (templates/blender/cast.json)']] as const) {
    const r = run('check', path.join(STUDIO, 'templates', 'blender', name));
    check(`check ${name}: ok, exit 0`, r.code === 0 && r.out === `${said}\n`, r);
  }

  console.log('\n== a broken record');
  const broken = put(path.join(root, 'broken', 'model.json'), { id: 'C01', ...RECORD, provenance: UNLICENSED, colour: 'red' });
  const bad = run('check', broken);
  check('check exits 1 and names provenance.licence and colour, one line each', bad.code === 1
    && bad.out === `${broken}: colour: not a model key (a model has id, name, kind, version, made, height, style, provenance, rig, face, proportions, size, checks, notes)\n`
    + `${broken}: provenance.licence: missing (an asset needs its source, id, url, title and licence)\n`, bad);

  console.log('\n== credits --film');
  const film = path.join(root, 'film');
  for (const [cid, provenance] of [['C01', ASSET], ['C02', { ...ASSET, id: 'chair', title: 'Chair', author: undefined, licence: 'CC0-1.0' }]] as const) {
    const v1 = path.join(film, 'cast', `${cid}-model`, 'model', 'v1');
    put(path.join(v1, 'model.json'), { id: cid, ...RECORD, provenance });
    put(path.join(v1, `${cid}-model-v1.blend`), '');
  }
  put(path.join(film, 'blender', 'cast.json'), { cast: { BAKER: { cid: 'C01', version: 1 }, CHAIR: { cid: 'C02', version: 1 } } });
  const credits = run('credits', '--film', film);
  check('the CC-BY model\'s line, and nothing for the CC0 one', credits.code === 0
    && credits.out === '"Baker" by Jo Maker, CC-BY-4.0 (https://poly.pizza/m/abc)\n', credits);
  const json = run('credits', '--film', film, '--json');
  const items = JSON.parse(json.out) as { tag: string; licence: string }[];
  check('--json: one item, BAKER\'s', json.code === 0 && items.length === 1 && items[0].tag === 'BAKER' && items[0].licence === 'CC-BY-4.0', items);
  console.log(`\nblender-model · ${checks} checks passed`);
}

try { main(); } catch (e) { console.error(e); process.exitCode = 1; } finally { rmSync(root, { recursive: true, force: true }); }
