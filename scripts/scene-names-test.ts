// npm run scene-names:test
// The scenes' shown names and part-number ids, checked on a temp film repo only (no real film is
// read or written, nothing paid for, no message reaches Alma):
//   helper    sceneLabel / sceneText / sceneBoth: a name where one is given, ids inside file names left alone, one pass
//   record    the record's checks: unknown folder, a name that is not an id, a name used twice, a name that is another
//             scene's folder id, not an object; a bad record is ignored whole, never a crash
//   pattern   S2, S2b, S2.1 read as scene ids; S2 < S2.1 < S2.10 < S2b < S3 < S10; FIX names, file names, shot tags,
//             links, take folders; what read S2 and S2b before still does
//   reader    a film with generations/S2.1/ (S2.1-scene.md, S2.1-prompt-v3.txt, takes/S2.1-take1-480p.mp4) has scene
//             S2.1 with its prompt and its take, sorted between S2 and S3; the record reaches FilmState.sceneNames
//   context   what Alma reads says "S2.1 (folder S7)" and names the record once; the chips' JSON stays as it was
//   command   npm run scene-names: --set, a refused --set (nothing written), --show, --clear (the file goes)
import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const root = mkdtempSync(path.join(os.tmpdir(), 'scene-names-test-'));
process.env.HARNESS_DIR = path.join(root, 'harness');
let bad = 0, n = 0;
const ok = (name: string, cond: boolean, got?: unknown): void => { n++; if (!cond) { bad++; console.error(`✗ ${name}${got === undefined ? '' : `: ${JSON.stringify(got)}`}`); } };
const eq = (name: string, got: unknown, want: unknown): void => ok(name, JSON.stringify(got) === JSON.stringify(want), got);

async function main(): Promise<void> {
  const L = await import('../src/lib/scene-id');
  const names = { S7: 'S2.1', S6: 'S3.1' };
  const ids = ['S1', 'S2', 'S3', 'S4', 'S5', 'S6', 'S7'];

  // ---- helper
  eq('helper: a named scene shows its name', L.sceneLabel(names, 'S7'), 'S2.1');
  eq('helper: a scene not named shows its id', L.sceneLabel(names, 'S2'), 'S2');
  eq('helper: no record, the id', L.sceneLabel(undefined, 'S7'), 'S7');
  eq('helper: a clip label', L.sceneText(names, 'S7 · take 1 · shot 2'), 'S2.1 · take 1 · shot 2');
  eq('helper: a place tag and words', L.sceneText(names, 'in S7 shot 1 · S6:3a · S2 take 4'), 'in S2.1 shot 1 · S3.1:3a · S2 take 4');
  eq('helper: ids inside file and folder names stay', L.sceneText(names, 'FIX-call-S7 · take 2 at generations/S7/takes/S7-take1-480p.mp4'), 'FIX-call-S7 · take 2 at generations/S7/takes/S7-take1-480p.mp4');
  eq('helper: S70 and S7b are other scenes', L.sceneText(names, 'S70, S7b and S7.'), 'S70, S7b and S2.1.');
  eq('helper: one pass (a name is never translated again)', L.sceneText({ S7: 'S2.1', S2: 'S1.1' }, 'S7 then S2'), 'S2.1 then S1.1');
  eq('helper: for Alma, both', L.sceneTextBoth(names, 'Retake · S7 shot 3'), 'Retake · S2.1 (folder S7) shot 3');
  eq('helper: sceneBoth', [L.sceneBoth(names, 'S7'), L.sceneBoth(names, 'S2')], ['S2.1 (folder S7)', 'S2']);
  eq('helper: film order by shown name', L.byShownName(ids.map((id) => ({ id })), names).map((x) => x.id), ['S1', 'S2', 'S7', 'S3', 'S6', 'S4', 'S5']);
  eq('helper: no names, the order as it was', L.byShownName(ids.map((id) => ({ id })), undefined).map((x) => x.id), ids);

  // ---- record
  eq('record: good', L.checkSceneNames(names, ids), { names });
  eq('record: none', L.checkSceneNames(undefined, ids), { names: {} });
  const refused = (raw: unknown) => { const r = L.checkSceneNames(raw, ids); return Object.keys(r.names).length === 0 && !!r.problem; };
  ok('record: a folder the film has not is refused', refused({ S9: 'S2.1' }));
  ok('record: a name that is not a scene id is refused', refused({ S7: 'the speech' }));
  ok('record: a name used twice is refused', refused({ S7: 'S2.1', S6: 'S2.1' }));
  ok('record: a name that is another scene\'s folder id is refused', refused({ S7: 'S3' }));
  ok('record: an array is refused', refused(['S7']));
  ok('record: a number for a name is refused', refused({ S7: 2.1 }));
  eq('record: a name equal to its own id is no name', L.checkSceneNames({ S7: 'S7' }, ids), { names: {} });

  // ---- pattern
  for (const x of ['S2', 'S2b', 'S2.1', 'S12.3', 'S2.1b']) ok(`pattern: ${x} is a scene id`, L.isSceneId(x));
  for (const x of ['S', 'S2.', 'S.1', 'S2-1', 'S2.1.1', 'FIX-S2', 's2', 'S2bb']) ok(`pattern: ${x} is not`, !L.isSceneId(x));
  ok('pattern: plain ids', L.SCENE_PLAIN.test('S2') && L.SCENE_PLAIN.test('S2.1') && !L.SCENE_PLAIN.test('S2b'));
  eq('pattern: parse', [L.parseSceneId('S2'), L.parseSceneId('S2.1'), L.parseSceneId('S2b')], [{ n: 2 }, { n: 2, part: 1 }, { n: 2, letter: 'b' }]);
  eq('pattern: the id as its folder is named', ['s3', 'S03', 'S2.1B', 'S02.01b', 'x3', 'S2.1.1'].map(L.sceneIdKey), ['S3', 'S3', 'S2.1b', 'S2.1b', undefined, undefined]);
  eq('pattern: lineage', ['S2.1b', 'S2b', 'S2.1', 'S2', 's02.1B', 'FIX-door-S2'].map(L.sceneLineage), [['S2.1b', 'S2.1', 'S2'], ['S2b', 'S2'], ['S2.1', 'S2'], ['S2'], ['S2.1b', 'S2.1', 'S2'], []]);
  eq('pattern: sorting', ['S3', 'S10', 'S2b', 'S2.10', 'S2.1', 'S2', 'S2.2', 'S1'].sort(L.compareSceneIds), ['S1', 'S2', 'S2.1', 'S2.2', 'S2.10', 'S2b', 'S3', 'S10']);
  const nat = (a: string, b: string) => a.localeCompare(b, undefined, { numeric: true });
  eq('pattern: the readers\' natural sort agrees', ['S3', 'S10', 'S2b', 'S2.10', 'S2.1', 'S2', 'S2.2', 'S1'].sort(nat), ['S1', 'S2', 'S2.1', 'S2.2', 'S2.10', 'S2b', 'S3', 'S10']);
  const { idsIn } = await import('../src/server/films/read/feed');
  eq('pattern: a card\'s ids', idsIn('S2.1 take 3 and S4b, FIX-call-S2.1 · take 2').sort(), ['FIX-call-S2.1', 'S2.1', 'S4'].sort());
  eq('pattern: a card\'s ids as before', idsIn('S2 take 3 and S4b, FIX-sign-S2a').sort(), ['FIX-sign-S2a', 'S2', 'S4'].sort());
  const { sceneOfFolder } = await import('../src/server/edit/shots');
  eq('pattern: take folders', [sceneOfFolder(['generations', 'S2.1', 'takes', 'take1']), sceneOfFolder(['generations', 'S2', 'takes']), sceneOfFolder(['generations', 'FIX-S6b-x']), sceneOfFolder(['generations', 'FIX-call-S2.1'])], ['S2.1', 'S2', 'S6', 'S2.1']);
  const { parseShotAt } = await import('../src/components/edit/openAt');
  eq('pattern: links', [parseShotAt('S2.1:7b'), parseShotAt('S4 shot 7')], [{ scene: 'S2.1', n: 7, tag: '7b' }, { scene: 'S4', n: 7 }]);
  const { sceneTag } = await import('../src/components/edit/shotCols');
  eq('pattern: shot tags', [sceneTag('S2.1:4'), sceneTag('S3:7a'), sceneTag('4')], [{ scene: 'S2.1', id: '4' }, { scene: 'S3', id: '7a' }, undefined]);

  // ---- reader: a temp film with S2, S2.1, S3 and a record
  const repo = path.join(root, 'repo');
  const film = path.join(repo, 'assets', 'films', 'sample-parts');
  const sceneMd = (id: string, t: string) => `# ${id} · ${t}\n\n**Length:** 8 s\n**Shots:** 2\n**Location:** L01 the hall\n`;
  for (const [id, t] of [['S2', 'The question'], ['S2.1', 'The speech'], ['S3', 'The walk']]) {
    const d = path.join(film, 'generations', id);
    mkdirSync(path.join(d, 'prompt'), { recursive: true });
    mkdirSync(path.join(d, 'takes'), { recursive: true });
    writeFileSync(path.join(d, `${id}-scene.md`), sceneMd(id, t));
    writeFileSync(path.join(d, 'prompt', `${id}-prompt-v3.txt`), 'a prompt');
    writeFileSync(path.join(d, 'takes', `${id}-take1-480p.mp4`), '');
  }
  writeFileSync(path.join(film, 'generations', 'S2.1', `S2.1-lines.json`), '[]');
  const { readScenes } = await import('../src/server/films/read/scenes');
  const { Warnings } = await import('../src/server/films/util');
  const warn = new Warnings();
  const { scenes } = await readScenes({ dir: film, warn }, [], []);
  eq('reader: the scenes, S2.1 between S2 and S3', scenes.map((s) => s.id), ['S2', 'S2.1', 'S3']);
  const s21 = scenes.find((s) => s.id === 'S2.1');
  eq('reader: S2.1 from its scene file', [s21?.title, s21?.seconds, s21?.shots], ['The speech', 8, 2]);
  eq('reader: S2.1-prompt-v3.txt', s21?.promptVersions.map((p) => p.version), ['v3']);
  eq('reader: takes/S2.1-take1-480p.mp4', s21?.takes.map((t) => t.id), ['take1']);
  ok('reader: S2\'s prompt and take are its own', scenes[0].promptVersions.length === 1 && scenes[0].takes.length === 1 && !scenes[0].takes.some((t) => t.path?.includes('S2.1')), scenes[0].takes);
  const { readSceneNames, sceneDirs } = await import('../src/server/films/read/sceneNames');
  eq('reader: the scene folders', (await sceneDirs(film)).sort(L.compareSceneIds), ['S2', 'S2.1', 'S3']);
  mkdirSync(path.join(film, 'harness'), { recursive: true });
  writeFileSync(path.join(film, 'harness', 'scene-names.json'), JSON.stringify({ S3: 'S2.2' }));
  eq('reader: the record read', await readSceneNames('sample-parts', film, ['S2', 'S2.1', 'S3']), { S3: 'S2.2' });
  writeFileSync(path.join(film, 'harness', 'scene-names.json'), '{ not json');
  const warned: string[] = [];
  const w0 = console.warn;
  console.warn = (m: string) => { warned.push(m); };
  eq('reader: a broken record is ignored', await readSceneNames('sample-parts', film, ['S2', 'S2.1', 'S3']), {});
  await readSceneNames('sample-parts', film, ['S2', 'S2.1', 'S3']);
  writeFileSync(path.join(film, 'harness', 'scene-names.json'), JSON.stringify({ S3: 'S2' }));
  eq('reader: a name that is a folder id is ignored', await readSceneNames('sample-parts', film, ['S2', 'S2.1', 'S3']), {});
  console.warn = w0;
  eq('reader: one plain warning a problem, in the server log', warned.length, 2);
  ok('reader: the warning says why', /scene-names\.json is ignored.*not valid JSON/.test(warned[0] ?? ''), warned);

  // ---- context
  const { buildContextBlock } = await import('../src/server/context');
  const block = buildContextBlock({ film: 'f', page: '/films/f/edit', pinned: 'Edit · S7', sceneNames: names,
    selected: [{ id: 'clip:V1:c7', label: 'Retake · S7 shot 3', about: 'Retake S7 shot 3 (take 1). The user says what should change' }, { id: 'clip:V1:c8', label: 'V1 · S6 · take 2 · 00:00:41:00' }] });
  ok('context: the about line', block.includes('- Retake · S2.1 (folder S7) shot 3: Retake S2.1 (folder S7) shot 3 (take 1)'), block);
  ok('context: a selected chip', block.includes('- V1 · S3.1 (folder S6) · take 2'), block);
  ok('context: the names said once', (block.match(/shown to the user by name/g) ?? []).length === 1 && block.includes('S2.1 is folder S7, S3.1 is folder S6'), block);
  ok('context: the chips\' JSON as they were', block.includes('"label":"Retake · S7 shot 3"'), block);
  ok('context: no names, no line', !buildContextBlock({ film: 'f', page: 'p', pinned: '', selected: [{ id: 'a', label: 'S7' }] }).includes('folder'));

  // ---- command, on the temp repo
  const cmd = (...a: string[]): { out: string; code: number } => {
    try { return { out: execFileSync('npx', ['tsx', 'scripts/scene-names.ts', '--repo', repo, '--film', 'sample-parts', ...a], { encoding: 'utf8', env: { ...process.env, HARNESS_SCENE_NAMES_TEST: '' } }), code: 0 }; }
    catch (e) { const x = e as { stdout?: string; status?: number }; return { out: x.stdout ?? '', code: x.status ?? 1 }; }
  };
  const rec = path.join(film, 'harness', 'scene-names.json');
  let r = cmd('--set', 'S3=S2.2');
  ok('command: --set writes the record', r.code === 0 && JSON.stringify(JSON.parse(readFileSync(rec, 'utf8'))) === '{"S3":"S2.2"}', r.out);
  ok('command: and says the order', r.out.includes('S2, S2.1, S2.2 (folder S3)'), r.out);
  r = cmd('--set', 'S3=S2');
  ok('command: a bad --set is refused, nothing written', r.code === 1 && /Refused/.test(r.out) && JSON.stringify(JSON.parse(readFileSync(rec, 'utf8'))) === '{"S3":"S2.2"}', r.out);
  r = cmd('--show');
  ok('command: --show', r.code === 0 && r.out.includes('S2.2 (folder S3)'), r.out);
  r = cmd('--clear', 'S3');
  ok('command: --clear of the last name removes the file', r.code === 0 && !existsSync(rec), r.out);

  console.log(`${n - bad} of ${n} checks passed`);
  process.exit(bad ? 1 : 0);
}

main().catch((e) => { console.error(e); process.exit(1); });
