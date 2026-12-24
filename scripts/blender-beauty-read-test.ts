// npx tsx scripts/blender-beauty-read-test.ts
// A Blender film's own render (a beauty run: previz/<G>/beauty/<G>-beauty-<n>.mp4 and .json, studio/tools/previz/kit/
// beauty.py) is never taken for a previz take by the app (#17). A made-up film in the temp folder has previz take 2 of S1
// and a later beauty 9 with other lines and another length, and a pick-up and a second film with a beauty run only:
//   - the scene's previz is take 2, and it counts one take; its spoken parts, its shots and its layout are take 2's;
//   - the Shots page's previz is take 2, and the Shot details page opens no beauty render as one;
//   - a pick-up with only a beauty render has no previz;
//   - the film with only a beauty render is not at the Previz stage; the one with a previz take is.
import assert from 'node:assert/strict';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const root = mkdtempSync(path.join(os.tmpdir(), 'hh-beauty-read-'));
process.on('exit', () => rmSync(root, { recursive: true, force: true }));
const repo = path.join(root, 'repo');
process.env.HARNESS_PUBLISHED_LINKS = path.join(root, 'Published links.md');
process.env.HARNESS_NO_CUT_WATCH = '1';
process.env.HARNESS_DIR = path.join(root, 'harness');
process.env.HARNESS_FILM_REPO = repo;
process.env.HARNESS_OTHER_REPOS = '';
process.env.HARNESS_FINAL_CUTS = path.join(root, 'final cuts');
process.env.HARNESS_DRIVE_ROOT = root;

const dirOf = (slug: string) => path.join(repo, 'assets', 'films', slug);
const put = (p: string, body = 'x') => { mkdirSync(path.dirname(p), { recursive: true }); writeFileSync(p, body); };
const record = (take: number, end: number, text: string, more: object = {}) => JSON.stringify({
  generation: 'S1', take, fps: 24, frames: end * 24, duration: end, shots: [{ id: '1', label: '1', t0: 0, t1: end }], lines: [{ who: 'ANNA', text, t: [0.5, 1.5] }], ...more,
});
const beauty = (dir: string, g: string) => {
  put(path.join(dir, 'previz', g, 'beauty', `${g}-beauty-9.mp4`));
  put(path.join(dir, 'previz', g, 'beauty', `${g}-beauty-9.json`), record(9, 9, 'The beauty line.', { beauty: { level: 'final' } }));
  put(path.join(dir, 'previz', g, 'beauty', `${g}-beauty.blend`));
  put(path.join(dir, 'previz', g, 'beauty', 'frames-10', 'f0001.png'));
};
const SHOWN = dirOf('with-previz'), ONLY = dirOf('beauty-only');
put(path.join(repo, 'films.txt'), 'with-previz\nbeauty-only\n');
for (const dir of [SHOWN, ONLY]) {
  put(path.join(dir, 'brief.md'), '# A film\n\n- Video: Blender, style cute\n');
  put(path.join(dir, 'generations', 'S1', 'S1-scene.md'), '# S1 · The line\n\n**Length:** 4 s\n**Shots:** 1\n');
  beauty(dir, 'S1');
}
put(path.join(SHOWN, 'previz', 'S1', 'S1-previz-take-2.mp4'));
put(path.join(SHOWN, 'previz', 'S1', 'S1-previz-take-2.json'), record(2, 4, 'The previz line.'));
beauty(SHOWN, 'FIX-hook-S1');

async function main(): Promise<void> {
  const { Warnings } = await import('../src/server/films/util');
  const { readScenes } = await import('../src/server/films/read/scenes');
  const { readShotList } = await import('../src/server/films/read/shotlist');
  const { readPickupWork } = await import('../src/server/films/read/pickups');
  const { previzPathOk } = await import('../src/server/films/read/previzTake');
  const { previzTakes } = await import('../src/server/edit/plan');
  const { readLayouts } = await import('../src/server/edit/layouts');
  const { buildRegistry } = await import('../src/server/films/registry');
  const film = (slug: string) => ({ slug, repo, dir: dirOf(slug), title: slug, show: (abs: string) => path.relative(repo, abs) });

  const read = async (dir: string) => readScenes({ dir, warn: new Warnings() }, [], []);
  const a = await read(SHOWN), b = await read(ONLY);
  const s1 = a.scenes.find((s) => s.id === 'S1');
  assert.equal(s1?.previzPath, 'previz/S1/S1-previz-take-2.mp4');
  assert.equal(s1?.more.previzTakes, 1);
  assert.equal(b.scenes.find((s) => s.id === 'S1')?.previzPath, undefined);

  const takes = await previzTakes(film('with-previz'), 'S1');
  assert.deepEqual(takes.map((t) => [t.n, t.lines[0]?.text, t.shots[0]?.t1]), [[2, 'The previz line.', 4]]);
  assert.deepEqual(await previzTakes(film('beauty-only'), 'S1'), []);
  assert.deepEqual((await readLayouts(film('with-previz'))).map((x) => [x.scene, x.layouts.map((l) => l.previz)]), [['S1', [[2]]]]);
  assert.deepEqual(await readLayouts(film('beauty-only')), []);

  const plan = async (slug: string) => (await readShotList(film(slug))).gens.find((g) => g.name === 'S1')?.previz;
  assert.equal(await plan('with-previz'), 'assets/films/with-previz/previz/S1/S1-previz-take-2.mp4');
  assert.equal(await plan('beauty-only'), undefined);
  assert.ok(previzPathOk('previz/S1/S1-previz-take-2.json') && !previzPathOk('previz/S1/beauty/S1-beauty-9.json') && !previzPathOk('previz/S1/beauty/S1-beauty-9.mp4'));

  const fix = (await readPickupWork({ dir: SHOWN, warn: new Warnings() }, a.scenes, a.unassignedPickups, undefined)).find((p) => p.name === 'FIX-hook-S1');
  assert.equal(fix?.previz, false);

  const stage = new Map((await buildRegistry()).films.map((f) => [f.slug, f.stage]));
  assert.equal(stage.get('with-previz'), 5);
  assert.ok((stage.get('beauty-only') ?? 0) < 5, `a film with only a beauty render is at stage ${stage.get('beauty-only')}`);
  console.log('ok · no beauty render is read as a previz');
}
main().catch((e: unknown) => { console.error(e); process.exit(1); });
