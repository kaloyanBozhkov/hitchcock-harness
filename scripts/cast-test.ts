// npm run cast:test
// The cast as the board and the character pages read it, on synthetic film folders of the shape
// A sample film has: a character taken whole from the library (a face pick file and a sheet, no rounds),
// a character in two looks whose video element is filed under its looks (elements/C04a, elements.json "C04a"), a group,
// a character with no lines, and one still at the face round. Checks the two lines that were false on 14 Nov ("no
// video element, waiting, asks for your go" and "wardrobe waiting for the face pick"), the cards' five parts, the
// character page's order, and the element read from the record, from a folder and from a look.
import { mkdtemp, mkdir, rm, writeFile } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { elementKeys, idRowSilent, readCharacters } from '../src/server/films/read/cast';
import { readLocations } from '../src/server/films/read/locations';
import { Warnings, type FilmCtx } from '../src/server/films/util';
import { castLines, facePath } from '../src/components/characters/Cards';
import { blockOrder } from '../src/components/characters/CharacterView';
import { clothingParts, faceDone, faceParts, elementParts, voiceDone, voiceParts } from '../src/components/lib/derive';
import { flowOf } from '../src/components/lib/flow';
import { waitItemsOf } from '../src/components/flow/waitList';
import { readTasteAll, tasteFor, type TastePickX } from '../src/server/films/read/taste';
import type { CharacterRef, FilmState } from '../src/server/types';
import { asksId, castByKind, castKey, groupLine, lookOfWait, memberOf, plainName, scenesWords, waitAbout } from '../src/components/lib/castKinds';
import { memberLine, castTabLine } from '../src/components/cast/CastTab';
import { CAST_PARTS, castLine, countedIn, stepWords } from '../src/components/characters/Cards';
import type { ScriptInfo } from '../src/server/films/read/script';
import { castKindState } from '../src/fixtures/castkinds';
import { isFilePath, wordsOnly } from '../src/lib/notPath';
import { voiceDoneLine } from '../src/components/lib/castKinds';
import { sheetVoice } from '../src/components/lib/sheetVoice';
import { memberRows } from '../src/lib/spendMatch';

let bad = 0, n = 0;
const ok = (name: string, cond: boolean, got?: unknown): void => { n++; if (!cond) { bad++; console.error(`✗ ${name}${got === undefined ? '' : `: ${JSON.stringify(got)}`}`); } };

const PNG = Buffer.from('89504e470d0a1a0a0000000d4948445200000001000000010806000000', 'hex');
const put = async (root: string, rel: string, body: string | Buffer = PNG) => {
  await mkdir(path.dirname(path.join(root, rel)), { recursive: true });
  await writeFile(path.join(root, rel), body);
};

async function film(): Promise<string> {
  const dir = await mkdtemp(path.join(os.tmpdir(), 'cast-test-'));
  // C01: from the library, whole: no rounds, the face and the sheet as pick files, the voice brought along
  await put(dir, 'cast/C01-maren/pick-face.png', Buffer.concat([PNG, Buffer.from('a')]));
  await put(dir, 'cast/C01-maren/pick.png', Buffer.concat([PNG, Buffer.from('b')]));
  // her 3D model's turntable picked (tools/blender/model.py pick): never the sheet
  await put(dir, 'cast/C01-maren/pick-model.png', Buffer.concat([PNG, Buffer.from('m')]));
  await put(dir, 'cast/C01-maren/pick-model-v2.png', Buffer.concat([PNG, Buffer.from('m2')]));
  await put(dir, 'cast/C01-maren/voice/element-line-5s.mp3', 'mp3');
  await put(dir, 'elements/C01/takes/take1/E-C01-take1-1080p.mp4', 'mp4');
  // C04: picked in round 1, two looks; the element is filed under the first look, in elements.json and on disk
  for (let i = 1; i <= 3; i++) await put(dir, `cast/C04-edda/r1-faces/C04-edda-r1-${i}.png`, Buffer.concat([PNG, Buffer.from(`x${i}`)]));
  await put(dir, 'cast/C04-edda/pick-face.png', Buffer.concat([PNG, Buffer.from('x2')]));
  await put(dir, 'cast/C04-edda/pick-wardrobe.png', Buffer.concat([PNG, Buffer.from('w')]));
  await put(dir, 'cast/C04-edda/pick.png', Buffer.concat([PNG, Buffer.from('s')]));
  await put(dir, 'cast/C04-edda/pick-C04b.png', Buffer.concat([PNG, Buffer.from('s2')]));
  await put(dir, 'elements/C04a/takes/take1/E-C04a-take1-480p.mp4', 'mp4');
  await put(dir, 'elements/C04a/takes/take1/E-C04a-take1-1080p.mp4', 'mp4');
  await put(dir, 'elements/C04b/E-C04b-v1-5s.prompt.txt', 'a prompt, no clip yet');
  // C05: the element only on disk, under the character's own ID
  for (let i = 1; i <= 2; i++) await put(dir, `cast/C05-neighbour/r1-faces/C05-neighbour-r1-${i}.png`, Buffer.concat([PNG, Buffer.from(`n${i}`)]));
  await put(dir, 'cast/C05-neighbour/pick-face.png', Buffer.concat([PNG, Buffer.from('n1')]));
  await put(dir, 'elements/C05/takes/take2/E-C05-take2-480p.mp4', 'mp4');
  // C03: no lines; C06-C07: a group; C08: still at the face round
  await put(dir, 'cast/C03-bram/r1-faces/C03-bram-r1-1.png', Buffer.concat([PNG, Buffer.from('c')]));
  await put(dir, 'cast/C03-bram/pick-face.png', Buffer.concat([PNG, Buffer.from('c')]));
  await put(dir, 'cast/C03-bram/pick.png', Buffer.concat([PNG, Buffer.from('cs')]));
  await put(dir, 'cast/C06-C07-sons/pick.png', Buffer.concat([PNG, Buffer.from('g')]));
  for (let i = 1; i <= 4; i++) await put(dir, `cast/C08-boy/r1-faces/C08-boy-r1-${i}.png`, Buffer.concat([PNG, Buffer.from(`b${i}`)]));
  await put(dir, 'elements.json', JSON.stringify({ elements: {
    C03: { id: 'img-c03', source: 'cast/C03-bram/pick.png' },
    C04a: { id: 'img-c04a', source: 'cast/C04-edda/pick.png', video_element: { draft_file: 'elements/C04a/takes/take1/E-C04a-take1-480p.mp4', final_file: 'elements/C04a/takes/take1/E-C04a-take1-1080p.mp4' } },
    C04b: { id: 'img-c04b', source: 'cast/C04-edda/pick-C04b.png' },
    'C06-C07': { id: 'img-sons' },
  } }));
  await put(dir, 'brief.md', '# Test\n\n## Cast\n- **C03 Bram**: the ferryman\'s boy, no lines\n');
  return dir;
}

/** A voice picked on Alma's card and recorded only in taste.md, before pick.py saved it in voices/ (a row that
 *  names option "3" bare once gave no pick, so the voice still showed as waiting). The bare option number is the pick; the picked voice is not on "Waiting for you". */
async function voiceFromTaste(): Promise<void> {
  const dir = await mkdtemp(path.join(os.tmpdir(), 'cast-test-voice-'));
  try {
    for (let i = 1; i <= 3; i++) {
      await put(dir, `cast/C02-tobias/r1-faces/C02-tobias-r1-${i}.png`, Buffer.concat([PNG, Buffer.from(`p${i}`)]));
      await put(dir, `voices/options/C02-tobias-r1-${i}.mp3`, 'mp3');
    }
    await put(dir, 'cast/C02-tobias/pick-face.png', Buffer.concat([PNG, Buffer.from('p1')]));
    await put(dir, 'voices/options.json', JSON.stringify({ C02: { name: 'Tobias', options: [1, 2, 3].map((o) => ({ option: o, round: 'r1', file: `voices/options/C02-tobias-r1-${o}.mp3` })) } }));
    const row = (pick: string): TastePickX => ({ film: 'Test', date: '2026-11-21', what: 'C02 Tobias: which voice (round 1)', prediction: '1', pick, right: false });
    const read = async (rows: TastePickX[]) => (await readCharacters({ dir, warn: new Warnings() }, undefined, rows, false)).find((c) => c.id === 'C02')!;
    const before = await read([]);
    ok('voice: options landed and nothing picked, the voice waits', !voiceDone(before) && before.voice?.rounds[0]?.candidates.length === 3, before.voice);
    const st = (c: CharacterRef) => ({ characters: [c], locations: [], scenes: [], spend: { lines: [] }, film: { status: 'in-progress' } } as unknown as FilmState);
    ok('voice: unpicked, it is a choice on "Waiting for you"', waitItemsOf(flowOf(st(before), [])).some((x) => x.key === 'gate:pick:C02:voice'), waitItemsOf(flowOf(st(before), [])).map((x) => x.key));
    const after = await read([row('3: 3 · 95 Hz, slow and dark, a middle range')]);
    ok('voice: the taste row\'s bare option "3" is the pick', after.voice?.pick?.candidateId === '3' && voiceDone(after), after.voice?.pick);
    ok('voice: the prediction "1" is read too', after.voice?.rounds[0]?.prediction === '1', after.voice?.rounds[0]?.prediction);
    ok('voice: a picked voice is not on "Waiting for you" and counts nothing', !waitItemsOf(flowOf(st(after), [])).length && flowOf(st(after), []).waiting === 0, waitItemsOf(flowOf(st(after), [])).map((x) => x.key));
    ok('voice: a number inside the words is not a pick ("about 3 voices")', !(await read([row('none yet: about 3 voices more')])).voice?.pick);
    // the kit's own record (pick.py): voices/cast.json names the picked preview; with no "chosen" in options.json and no
    // taste row, that entry alone is the pick (Tobias's voice as the film holds it)
    await put(dir, 'voices/cast.json', JSON.stringify({ C02: { name: 'Tobias', source: 'design option 3 (r1 round)', preview: 'voices/options/C02-tobias-r1-3.mp3', note: 'picked on the voice card' } }));
    const kit = await read([]);
    ok('voice: voices/cast.json alone is the pick, option 3 from its preview and source', kit.voice?.pick?.candidateId === '3' && voiceDone(kit), kit.voice?.pick);
    ok('voice: picked in cast.json, not on "Waiting for you"', !waitItemsOf(flowOf(st(kit), [])).length, waitItemsOf(flowOf(st(kit), [])).map((x) => x.key));
    // a person's own recordings (pick.py --own, #156): the round that landed before asks nothing any more, with a line recorded and without
    await put(dir, 'voices/cast.json', JSON.stringify({ C02: { name: 'Tobias', voice_type: 'own', source: 'own recording' } }));
    const own = await read([]);
    ok('own recording: no voice to pick, and nothing on "Waiting for you"', voiceDone(own) && !!own.voice?.own && !waitItemsOf(flowOf(st(own), [])).length, own.voice);
    ok('own recording: said so on the person\'s page and at the Voices step', voiceDoneLine(own, 'x') === 'Own recording' && voiceParts(st(own), [])[0]?.line === 'own recording', [voiceDoneLine(own, 'x'), voiceParts(st(own), [])[0]]);
    await put(dir, 'audio/lines/V01-tobias.wav', 'wav');
    await put(dir, 'audio/lines.json', JSON.stringify([{ id: 'V00', character: 'C02', file: 'audio/lines/V00-tobias.wav' }, { id: 'V01', character: 'C02', own: true, file: 'audio/lines/V01-tobias.wav', seconds: 2.1 }]));
    ok('own recording: its first recorded line is the voice to hear', sheetVoice([await read([])], 'C02')?.picked?.path === 'audio/lines/V01-tobias.wav');
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
}

/** The clothing picked on Alma's card: the harness writes the taste.md row at the press
 *  with the card's title, "C01 Maren: which clothing? (round 1)", and the option "C01-r5-2"; that row is the pick at
 *  once, before Alma copies pick-wardrobe.png, so the app's own clothing entry does not come back meanwhile. */
async function clothingFromTaste(): Promise<void> {
  const dir = await mkdtemp(path.join(os.tmpdir(), 'cast-test-clothing-'));
  try {
    await put(dir, 'cast/C01-maren/r1-faces/C01-r1-1.png', Buffer.concat([PNG, Buffer.from('f1')]));
    await put(dir, 'cast/C01-maren/pick-face.png', Buffer.concat([PNG, Buffer.from('f1')]));
    for (const i of [1, 2, 3, 4]) await put(dir, `cast/C01-maren/r5-wardrobe/C01-r5-${i}.png`, Buffer.concat([PNG, Buffer.from(`w${i}`)]));
    const row = (what: string, pick: string): TastePickX => ({ film: 'Test', date: '2026-11-30', what, prediction: 'C01-r5-4', pick, right: false });
    const read = async (rows: TastePickX[]) => (await readCharacters({ dir, warn: new Warnings() }, undefined, rows, false)).find((c) => c.id === 'C01')!;
    const st = (c: CharacterRef) => ({ characters: [c], locations: [], scenes: [], spend: { lines: [] }, film: { status: 'in-progress' } } as unknown as FilmState);
    const before = await read([]);
    ok('clothing: the round landed and nothing picked, the app lists its clothing entry', waitItemsOf(flowOf(st(before), [])).some((x) => x.key === 'gate:pick:C01:clothing'), waitItemsOf(flowOf(st(before), [])).map((x) => x.key));
    const after = await read([row('C01 Maren: which clothing? (round 1)', '**C01-r5-2**: 2 · Rich: the oilskin coat over a grey wool jumper')]);
    ok('clothing: the harness\'s row "which clothing?" is the pick (r5-2), and the prediction is read', after.wardrobe?.pick?.candidateId === 'r5-2' && after.wardrobe.rounds[0]?.prediction === 'r5-4', [after.wardrobe?.pick, after.wardrobe?.rounds[0]?.prediction]);
    ok('clothing: picked by that row, the entry is not on "Waiting for you"', !waitItemsOf(flowOf(st(after), [])).some((x) => x.key === 'gate:pick:C01:clothing'), waitItemsOf(flowOf(st(after), [])).map((x) => x.key));
    const face = await read([row('C01 Maren: which face? (in the oilskin clothing)', '**C01-r5-2**: 2')]);
    ok('clothing: a face row that mentions clothing stays a face row (no clothing pick from it)', !face.wardrobe?.pick, face.wardrobe?.pick);
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
}

/** A character made from one picture (a film's C03): cast/C03-lamplighter/pick.png, no
 *  pick-face.png, no rounds. Not approved by itself; Alma's taste row "C03 lock: … " with the pick **locked** approves
 *  it, and so it does when it sits after an empty line inside the record's table (taste.md had one,
 *  and every row after it was read as no row). */
async function onePictureSheet(): Promise<void> {
  const dir = await mkdtemp(path.join(os.tmpdir(), 'cast-test-onepic-'));
  try {
    await put(dir, 'cast/C03-lamplighter/pick.png');
    const read = async (rows: TastePickX[]) => (await readCharacters({ dir, warn: new Warnings() }, undefined, rows, false)).find((c) => c.id === 'C03')!;
    const st = (c: CharacterRef) => ({ characters: [c], locations: [], scenes: [], spend: { lines: [] }, film: { status: 'in-progress' } } as unknown as FilmState);
    const before = await read([]);
    ok('one picture: the sheet is read, not approved', before.sheet?.path === 'cast/C03-lamplighter/pick.png' && !before.sheet.approved && !before.reused, before.sheet);
    ok('one picture: its sheet waits in "Waiting for you"', waitItemsOf(flowOf(st(before), [])).some((x) => x.key === 'gate:pick:C03:sheet'), waitItemsOf(flowOf(st(before), [])).map((x) => x.key));
    const repo = await mkdtemp(path.join(os.tmpdir(), 'cast-test-taste-'));
    try {
      const head = '| Date | Film | Choice | The candidates | The pick | The user\'s words | Predicted | Right? | What it says |\n|---|---|---|---|---|---|---|---|---|\n';
      const old = '| 2026-11-30 | Old Film | C01 sheet | v1 (1) | **approved** | – | – | – | x |\n';
      const lock = '| 2026-12-18 | Test | C03 lock: the lamplighter (sheet v1, made as a test picture; no face round, no voice) | cast/C03-lamplighter/pick.png (1) | **locked** | "ok" | – | – | Locked as shown. |\n';
      await writeFile(path.join(repo, 'taste.md'), `# Taste\n\n## The record\n\n${head}${old}\n${lock}\n## Score\n\n| a | b |\n|---|---|\n| 1 | 2 |\n`);
      const w = new Warnings();
      const all = await readTasteAll(repo, w);
      const rows = tasteFor(all, ['Test']);
      ok('taste: a row after an empty line inside the table is read', rows.length === 1 && rows[0].what.startsWith('C03 lock') && rows[0].pick === 'locked', all.map((r) => r.what));
      ok('taste: the empty line is named in the warnings, and the next table stays its own', w.list.some((x) => /line 8: an empty line inside the table/.test(x)) && all.length === 2, w.list);
      const after = await read(rows);
      ok('one picture: Alma\'s "C03 lock" row approves it', after.sheet?.approved === true, after.sheet);
      ok('one picture: approved, its sheet no longer waits', !waitItemsOf(flowOf(st(after), [])).some((x) => x.key === 'gate:pick:C03:sheet'), waitItemsOf(flowOf(st(after), [])).map((x) => x.key));
    } finally {
      await rm(repo, { recursive: true, force: true });
    }
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
}

async function main(): Promise<void> {
const dir = await film();
try {
  const ctx: FilmCtx = { dir, warn: new Warnings() };
  const chars = await readCharacters(ctx, undefined, [], false);
  const by = (id: string): CharacterRef => chars.find((c) => c.id === id)!;
  ok('every character read', chars.map((c) => c.id).join() === 'C01,C03,C04,C05,C06-C07,C08', chars.map((c) => c.id));

  // elementKeys
  ok('keys: the ID, then its looks, first look first, once each', elementKeys('C04', ['C04b', 'C04a', 'C04', 'C04a', 'C040', 'C05a']).join() === 'C04,C04a,C04b', elementKeys('C04', ['C04b', 'C04a', 'C04', 'C04a', 'C040', 'C05a']));
  ok('keys: a group ID is matched as it is', elementKeys('C06-C07', ['C06-C07']).join() === 'C06-C07');

  // false line 1: Edda has a video element, filed under her first look
  const x = by('C04');
  ok('C04: the element is final, from the look C04a', x.element?.state === 'final' && x.element.path === 'elements/C04a/takes/take1/E-C04a-take1-1080p.mp4', x.element);
  ok('C04: registered as an image element through his looks', x.imageElement === true);
  ok('C04: the card says Video element done', castLines(x).find((l) => l.key === 'elements')?.mark === 'done', castLines(x));
  ok('C04: the flow counts his element final', elementParts({ characters: chars, film: { status: 'in-progress' } } as unknown as FilmState, []).find((p) => p.id === 'C04')?.line === 'Video element · done');
  ok('C04: his page opens on the video element', blockOrder(x)[0] === 'element', blockOrder(x));
  // the same from a folder alone, under the character's own ID
  ok('C05: a draft found on disk under elements/C05', by('C05').element?.state === 'draft' && by('C05').element?.path === 'elements/C05/takes/take2/E-C05-take2-480p.mp4', by('C05').element);
  ok('C01: a final found on disk under elements/C01', by('C01').element?.state === 'final');

  // false line 2: Maren, taken from the library, has her face and clothing
  const d = by('C01');
  ok('C01: reused (pick files, no rounds)', d.reused === true && !d.face, d);
  ok('C01: the sheet is pick.png, never the model\'s pick-model-v2.png', d.sheet?.path === 'cast/C01-maren/pick.png', d.sheet);
  ok('C01: the face counts as picked', faceDone(d));
  ok('C01: her face shows from the pick file', facePath(d) === 'cast/C01-maren/pick-face.png', facePath(d));
  const cloth = clothingParts({ characters: chars, film: { status: 'in-progress' } } as unknown as FilmState, []).find((p) => p.id === 'C01');
  ok('C01: clothing is not "waiting for the face pick"', cloth?.state === 'done' && !/face pick/.test(cloth.line), cloth);
  ok('C01: the card says Face and Clothing done', ['faces', 'clothing'].every((k) => castLines(d).find((l) => l.key === k)?.mark === 'done'), castLines(d));
  ok('C01: the voice brought along counts', castLines(d).find((l) => l.key === 'voices')?.mark === 'done');

  // the others, so the cards fill in as picks are made
  ok('C03: no lines, so no voice and no video element needed', castLines(by('C03')).filter((l) => l.mark === 'none').map((l) => l.key).join() === 'voices,elements', castLines(by('C03')));
  ok('C03: his page is the sheet then the face, no element or voice', blockOrder(by('C03')).join() === 'sheet,face', blockOrder(by('C03')));
  ok('C06-C07: a group needs no face of its own', castLines(by('C06-C07'))[0].mark === 'none');
  ok('C06-C07: the page is the group sheet alone', blockOrder(by('C06-C07')).join() === 'sheet', blockOrder(by('C06-C07')));
  const boy = by('C08');
  ok('C08: still at the face round: nothing done', castLines(boy).every((l) => l.mark === 'todo'), castLines(boy));
  ok('C08: his page shows the sheet first while there is no element', blockOrder(boy).join() === 'sheet,element,face,voice', blockOrder(boy));
  // the script's note "(no lines)" is not kept in the shown name (Maren's "the lamp boy (no lines)")
  const script = { versions: [], lines: [], markdown: '', names: new Map([['C03', 'the Lamplighter (no lines)'], ['C08', 'the Boy']]), roles: new Map() } as unknown as ScriptInfo;
  const named = await readCharacters(ctx, script, [], false);
  ok('name: "(no lines)" is taken off the name, the character still silent', named.find((c) => c.id === 'C03')?.name === 'the Lamplighter' && named.find((c) => c.id === 'C03')?.silent === true, named.find((c) => c.id === 'C03'));
  ok('C08: clothing waits for the face pick, truly', clothingParts({ characters: chars, film: { status: 'in-progress' } } as unknown as FilmState, []).find((p) => p.id === 'C08')?.line === 'waiting for the face pick');
} finally {
  await rm(dir, { recursive: true, force: true });
}
await voiceFromTaste();
await clothingFromTaste();
await onePictureSheet();
await propVersions();
byKind();
reviewR3();
console.log(`${n - bad} of ${n} checks passed`);
if (bad) process.exit(1);
}

/** A prop made in versions at its root, no round folders (a rowing boat, P05-rowing-boat-v1 … v4 and
 *  pick.png a copy of v4: its page showed no earlier pictures): the versions are its one round, the
 *  pick the one pick.png copies, the three others its earlier pictures. A prop of one picture has none. */
async function propVersions(): Promise<void> {
  const dir = await mkdtemp(path.join(os.tmpdir(), 'cast-test-prop-'));
  try {
    await put(dir, 'locations/L01-street/master.png');
    for (let i = 1; i <= 4; i++) await put(dir, `props/P05-rowing-boat/P05-rowing-boat-v${i}.png`, Buffer.concat([PNG, Buffer.from('v'.repeat(i))]));
    await put(dir, 'props/P05-rowing-boat/pick.png', Buffer.concat([PNG, Buffer.from('vvvv')]));
    await put(dir, 'props/P05-rowing-boat/P05-rowing-boat-v1.prompt.txt', 'a prompt');
    await put(dir, 'props/P06-fruit/P06-fruit-v1.png', Buffer.concat([PNG, Buffer.from('f')]));
    await put(dir, 'props/P06-fruit/pick.png', Buffer.concat([PNG, Buffer.from('f')]));
    const locs = await readLocations({ dir, warn: new Warnings() }, new Map(), new Map(), new Map(), new Map(), []);
    const car = locs[0]?.props?.find((p) => p.id === 'P05');
    ok('a prop in root versions: one round of its four versions', car?.rounds?.length === 1 && car.rounds[0].candidates.map((c) => c.id).join() === 'v1,v2,v3,v4', car?.rounds);
    ok('a prop in root versions: the pick is the version pick.png copies', car?.pick === 'v4', car?.pick);
    // working files beside the versions (a painted tide chart): inputs, crops, show copies, comparisons
    // and an upscale are not versions; a "-9x16" or "-cleaned" version still is
    for (const f of ['P02-tide-chart-v1.png', 'P02-tide-chart-v4-9x16.png', 'P02-tide-chart-v5-cleaned.png', 'P02-input-chart-crop.png', 'P02-input-v2-cropped.png',
      'P02-real-chart-scan-4x.png', 'P02-tide-chart-v4-show.jpg', 'P02-tide-chart-v3-beside-keeper.jpg', 'P02-v5-as-photographed-beside-cleaned.jpg', 'P05-closing-picture-v1.png']) await put(dir, `props/P02-tide-chart/${f}`, Buffer.concat([PNG, Buffer.from(f)]));
    const chart = (await readLocations({ dir, warn: new Warnings() }, new Map(), new Map(), new Map(), new Map(), []))[0]?.props?.find((p) => p.id === 'P02');
    ok('a prop\'s working files are not versions', chart?.rounds?.length === 1 && chart.rounds[0].candidates.map((c) => c.id).join() === 'v1,v4-9x16,v5-cleaned', chart?.rounds?.map((r) => r.candidates.map((c) => c.id)));
    await rm(path.join(dir, 'props/P02-tide-chart'), { recursive: true, force: true });
    const st = structuredClone(castKindState('sample-cast-looks')!);
    st.locations = [{ ...st.locations[0], props: locs[0].props }, ...st.locations.slice(1).map((l) => ({ ...l, props: [] }))];
    const cb = castByKind(st, flowOf(st, []));
    ok('the rowing boat\'s page: its three earlier pictures', memberOf(cb, 'P05')?.earlier?.length === 3, memberOf(cb, 'P05')?.earlier);
    ok('a prop of one picture: no earlier pictures', !memberOf(cb, 'P06')?.earlier, memberOf(cb, 'P06')?.earlier);
    // root versions beside a round folder (another film's City Plan: v1, v2 at the root, r2-map of 3 here, pick.png
    // a copy of v2): the versions are a round of their own, the pick is v2, and every other picture is an earlier one
    await put(dir, 'props/P08-city-plan/P08-city-plan-v1.png', Buffer.concat([PNG, Buffer.from('c')]));
    await put(dir, 'props/P08-city-plan/P08-city-plan-v2.png', Buffer.concat([PNG, Buffer.from('cc')]));
    for (let i = 1; i <= 3; i++) await put(dir, `props/P08-city-plan/r2-map/P08-map-${i}.png`, Buffer.concat([PNG, Buffer.from('m'.repeat(i + 2))]));
    await put(dir, 'props/P08-city-plan/pick.png', Buffer.concat([PNG, Buffer.from('cc')]));
    const locs2 = await readLocations({ dir, warn: new Warnings() }, new Map(), new Map(), new Map(), new Map(), []);
    const plan = locs2[0]?.props?.find((p) => p.id === 'P08');
    ok('root versions beside a round folder: both are rounds', plan?.rounds?.map((r) => r.id).sort().join() === 'r2-map,versions', plan?.rounds?.map((r) => r.id));
    ok('root versions beside a round folder: the pick is the version pick.png copies', plan?.pick === 'v2', plan?.pick);
    const st2 = structuredClone(castKindState('sample-cast-looks')!);
    st2.locations = [{ ...st2.locations[0], props: locs2[0].props }, ...st2.locations.slice(1).map((l) => ({ ...l, props: [] }))];
    const cb2 = castByKind(st2, flowOf(st2, []));
    ok('the City Plan\'s page: its four earlier pictures (5 made, 1 picked)', memberOf(cb2, 'P08')?.earlier?.length === 4, memberOf(cb2, 'P08')?.earlier);
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
}

/** The cast by kind on the sample states: one person per lettered look family, the
 *  groups, the counts the board, the Cast tab and the person's page share, the stages equal to the step pages. */
function byKind(): void {
  const row = '| character | C01, C02… | C01 Maren · C02 Tobias · C04 the lamp boy (no lines) · C05 the fiddler (no lines) |';
  ok('ID row of several: "no lines" is the lamp boy\'s, not Maren\'s', !idRowSilent(row, 'C01') && !idRowSilent(row, 'C02') && idRowSilent(row, 'C04') && idRowSilent(row, 'C05'));
  ok('ID row of one: said anywhere in it', idRowSilent('| character | C03 | THE ASSISTANT, a young man; silent; reused |', 'C03') && !idRowSilent('| character | C05 | THE FIRST STUDENT, who asks |', 'C05'));
  ok('key: a look', JSON.stringify(castKey({ id: 'C01b' })) === '{"base":"C01","look":"b"}');
  ok('key: a group look', JSON.stringify(castKey({ id: 'C06a-C06a', extra: true })) === '{"base":"C06","look":"a"}');
  ok('key: a group of one number', JSON.stringify(castKey({ id: 'C04-C04', extra: true })) === '{"base":"C04"}');
  ok('key: two numbers stay one group', castKey({ id: 'C06-C07', extra: true }).base === 'C06-C07');
  ok('scenes: four or more read as a span', scenesWords(['S1', 'S2', 'S3', 'S5']) === 'S1 to S5' && scenesWords(['S1', 'S3']) === 'S1, S3');

  const start = castKindState('sample-cast-start')!;
  const c0 = castByKind(start, flowOf(start, []));
  ok('just started: nothing listed, the six stages at 0', !c0.listed && c0.stages.length === 6 && c0.stages.every((x) => x.done === 0), c0.stages);

  const s = castKindState('sample-cast-looks')!;
  const flow = flowOf(s, []);
  const c = castByKind(s, flow);
  const names = (k: 'speaking' | 'silent' | 'object') => c.groups[k].members.map((m) => m.id).join();
  ok('looks: Maren is one person, not four', names('speaking') === 'C01,C02,C03', names('speaking'));
  ok('looks: silent first, then the groups', names('silent') === 'C04,C06,C07-C07', names('silent'));
  ok('objects: every prop once', names('object') === 'P01,P02,P03', names('object'));
  const maren = memberOf(c, 'C01b')!;
  ok('a look\'s ID finds its person', maren.id === 'C01');
  ok('Maren: three looks in film order', maren.looks.map((l) => l.id).join() === 'C01a,C01b,C01c', maren.looks.map((l) => l.id));
  ok('Maren: a look\'s scenes from the scene files', maren.looks[0].scenes.join() === 'S1,S2', maren.looks[0].scenes);
  ok('Maren: the storm-coat sheet waits, in her look and on her row', maren.looks[2].state === 'waiting' && maren.state === 'now' && maren.waiting.length === 1, maren.waiting.map((w) => w.key));
  ok('Maren: her count is face, voice, her element and 3 parts a look', maren.of === 12 && maren.done === 10, [maren.done, maren.of]);
  ok('the wait is the same item as in Waiting for you', waitItemsOf(flow).some((w) => w.key === maren.waiting[0].key));
  const ant = memberOf(c, 'C02')!;
  ok('Tobias: a look named in the scenes with no folder is to make', ant.looks.some((l) => l.id === 'C02b' && l.toMake && l.scenes.join() === 'S3,S5,S7'), ant.looks);
  const lib = memberOf(c, 'C03')!;
  ok('Edda: from the library, done, its film named', lib.reused === true && lib.state === 'done' && lib.reusedFrom === 'The Tide Line');
  const guests = memberOf(c, 'C06b-C06b')!;
  ok('guests: one group with two looks, non-speaking', guests.id === 'C06' && guests.kind === 'silent' && guests.group === true && guests.looks.length === 2 && guests.name === 'Guests', guests);
  ok('guests: a group look\'s scenes from "C06a"', guests.looks[0].scenes.join() === 'S1,S2', guests.looks[0].scenes);
  const cls = memberOf(c, 'C07-C07')!;
  ok('the class: no face, no voice, 0 of 3', cls.of === 3 && cls.done === 0 && cls.tiles[0].mark === 'none', [cls.done, cls.of]);
  ok('board line names what is not started', groupLine(c.groups.silent) === '2 of 3 done · The class: not started', groupLine(c.groups.silent));
  const cup = memberOf(c, 'P02')!;
  ok('the plain cup: not used, not counted', cup.notUsed === true && c.groups.object.of === 2, [cup.notUsed, c.groups.object.of]);
  const car = memberOf(c, 'P03')!;
  ok('the rowing boat: its place is the location of the same name', car.place?.id === 'L02' && car.tiles.map((t) => t.key).join() === 'picture,inside', car.place);
  ok('the rowing boat: its pictures not picked are the earlier ones', car.earlier?.length === 3, car.earlier);
  const st = (k: string) => c.stages.find((x) => x.key === k)!;
  ok('stages: Faces counts what the Faces step lists', st('faces').of === flow.nodes.faces.parts.length && st('faces').done === flow.nodes.faces.parts.filter((p) => p.state === 'done').length);
  ok('stages: Sheets waits for you while a sheet waits', st('sheet').mark === 'now', st('sheet'));
  ok('stages: Props counts the used props', st('props').of === 2 && st('props').done === 2, st('props'));

  ok('faces: one face per person, a look is not a face', st('faces').of === 4 && !flow.nodes.faces.parts.some((p) => /^C\d+[a-z]$/.test(p.id)), flow.nodes.faces.parts.map((p) => p.id));
  ok('faces: the Faces step never lists a look', !faceParts(s, []).some((p) => p.id === 'C01a'));
  ok('Tobias\'s look to make: its element is an image element like his other looks', ant.looks.find((l) => l.id === 'C02b')?.tiles.find((t) => t.key === 'element')?.label === 'Image el.', ant.looks.map((l) => l.tiles.map((t) => t.label)));
  ok('stages: a look to make keeps Clothing and Sheets from reading done', st('clothing').done < st('clothing').of && st('clothing').mark !== 'done' && st('sheet').done < st('sheet').of, [st('clothing'), st('sheet')]);
  ok('a silent one\'s name drops "(no lines)"', plainName('the lamp boy (no lines)') === 'the lamp boy' && plainName('Silent Bob') === 'Silent Bob');
  ok('a group\'s row line says it is a group of extras', memberLine(cls).startsWith('Group of extras'), memberLine(cls));
  ok('Pick on its card: the look\'s own block, one id each', asksId('C01c') === 'asks-C01c' && asksId() === 'asks' && lookOfWait(maren, maren.waiting[0])?.id === 'C01c');
  ok('the tab line counts the objects as the box does', /2 objects \(1 not used\)/.test(castTabLine(c)), castTabLine(c));
  // a ticked face shows a picture: a silent one with no face round wears the face made inside the sheet
  const noFace = structuredClone(s);
  const lampBoy = noFace.characters.find((x) => x.id === 'C04')!;
  delete lampBoy.face; delete lampBoy.picks!.face;
  const lampM = memberOf(castByKind(noFace, flowOf(noFace, [])), 'C04')!;
  ok('a ticked face tile has a picture (the sheet when there is no face file)', lampM.tiles[0].mark === 'done' && lampM.tiles[0].path === lampBoy.sheet?.path && lampM.avatar === lampBoy.sheet?.path, lampM.tiles[0]);

  // amber only when a card asks: a group picture with no record of a yes, and nothing about it in Waiting for you
  const grp = structuredClone(s);
  grp.characters = grp.characters.filter((x) => x.id !== 'C07-C07');
  grp.characters.push({ id: 'C08-C08', name: 'Students', folder: 'cast/C08-C08-students', extra: true, sheet: { path: 'cast/C08-C08-students/pick.png' }, element: { state: 'none' } } as CharacterRef);
  const gc = castByKind(grp, flowOf(grp, []));
  const stu = memberOf(gc, 'C08-C08')!;
  ok('a group picture nothing asks about: done, not amber', stu.state === 'done' && stu.tiles.every((t) => t.mark !== 'now') && !/yours to look at/.test(groupLine(gc.groups.silent)), [stu.state, stu.tiles.map((t) => `${t.key}:${t.mark}`), groupLine(gc.groups.silent)]);
  grp.feed = { counts: {}, ...grp.feed, asks: [...(grp.feed?.asks ?? []), { key: 'stu', place: 'sheet', title: 'Students: the group picture, yes?', ids: ['C08-C08'], ask: { kind: 'yes' } } as never] };
  const stu2 = memberOf(castByKind(grp, flowOf(grp, [])), 'C08-C08')!;
  ok('the same picture with a card asking: amber, and the card is on the row', stu2.state === 'now' && stu2.waiting.length === 1 && stu2.tiles.some((t) => t.mark === 'now'), [stu2.state, stu2.waiting.length]);
  ok('no member is amber without a card in Waiting for you', c.all.every((m) => m.state !== 'now' || m.waiting.length > 0), c.all.filter((m) => m.state === 'now' && !m.waiting.length).map((m) => m.id));

  // a delivered film whose silent people and groups have no image element id in elements.json (for one): every counted member is done, as every stage is
  const dlv = structuredClone(castKindState('sample-cast-done')!);
  dlv.film = { ...dlv.film, status: 'delivered' };
  for (const x of dlv.characters) if (x.silent || x.extra) delete x.imageElement;
  const cdl = castByKind(dlv, flowOf(dlv, []));
  ok('delivered, no image element ids: every counted member done', cdl.all.filter((m) => !m.notUsed).every((m) => m.state === 'done'), cdl.all.filter((m) => !m.notUsed && m.state !== 'done').map((m) => `${m.id} ${m.done}/${m.of}`));
  ok('delivered, no id: the image element says, in plain words, it is not in the elements list (not "registered")', /^Made from the sheet · not recorded in the elements list$/.test(memberOf(cdl, 'C04')!.tiles.find((t) => t.key === 'element')?.words ?? ''), memberOf(cdl, 'C04')!.tiles);
  ok('delivered: the Non-speaking box reads all done', cdl.groups.silent.done === cdl.groups.silent.of && cdl.stages.every((x) => x.done === x.of), [cdl.groups.silent, cdl.stages]);
  // in progress, the same: a silent one's image element is done once its sheet is, as the Elements step says
  const inProg = structuredClone(castKindState('sample-cast-done')!);
  for (const x of inProg.characters) if (x.silent || x.extra) delete x.imageElement;
  const cip = castByKind(inProg, flowOf(inProg, []));
  const cupDone = memberOf(cip, 'C04')!;
  ok('in progress: the sheet done, the image element done', cupDone.tiles.find((t) => t.key === 'element')?.mark === 'done' && cupDone.state === 'done', cupDone.tiles);
  const noSheet = structuredClone(inProg);
  delete noSheet.characters.find((x) => x.id === 'C04')!.sheet;
  const cupTodo = memberOf(castByKind(noSheet, flowOf(noSheet, [])), 'C04')!;
  ok('in progress: no sheet yet, the image element is still to make', cupTodo.tiles.find((t) => t.key === 'element')?.mark === 'todo', cupTodo.tiles);

  // Alma's own card about a look's sheet keeps only the person's ID; the
  // look still waits on it, its card sits in the look's block, the person's own marks are not taken by it
  const alma = structuredClone(s);
  alma.feed = { counts: {}, ...alma.feed, asks: [...(alma.feed?.asks ?? []), { key: 'c01c-sheet', id: 'C01c-sheet', place: 'sheet', title: 'C01c Storm coat: approve the sheet?', ids: ['C01'], ask: { kind: 'yes' } } as never] };
  const af = flowOf(alma, []);
  const ac = memberOf(castByKind(alma, af), 'C01')!;
  const c01c = ac.looks.find((l) => l.id === 'C01c')!;
  const almaItem = waitItemsOf(af).find((w) => w.card?.key === 'c01c-sheet');
  ok('Alma\'s card about a look: the gate\'s pick for it is dropped as covered, her card is the one waiting', !!almaItem && !waitItemsOf(af).some((w) => w.gate?.id === 'C01c'), waitItemsOf(af).map((w) => w.key));
  ok('Alma\'s card about a look: the look waits, its Sheet tile is yours to look at', c01c.state === 'waiting' && c01c.tiles.find((t) => t.key === 'sheet')?.mark === 'now', c01c.tiles.map((t) => `${t.key}:${t.mark}`));
  ok('Alma\'s card about a look: it sits in the look\'s block, not the person\'s loose one', !!almaItem && lookOfWait(ac, ac.waiting.find((w) => w.key === almaItem.key)!)?.id === 'C01c', ac.waiting.map((w) => w.key));
  ok('a card naming a look is about the look, not its person; a look of another number is not', !!almaItem && waitAbout(almaItem, 'C01c') && !waitAbout(almaItem, 'C01') && !waitAbout(almaItem, 'C01b'));
  ok('the person\'s face is not amber over a card about a look', ac.tiles.find((t) => t.key === 'face')?.mark !== 'now');

  // the step pages the stages open count and list as the pills do ("Sheets 8 of 8" opened
  // "12 of 15 done"): a person's looks are counted inside their card, the groups shown and not counted
  for (const [label, st0] of [['looks', s], ['done', castKindState('sample-cast-done')!], ['started', start]] as const) {
    const cx = castByKind(st0, flowOf(st0, []));
    const people = [...cx.groups.speaking.members, ...cx.groups.silent.members];
    for (const part of CAST_PARTS) {
      const st = cx.stages.find((x) => x.key === part)!;
      const counted = people.filter((m) => countedIn(m, part));
      const items = part === 'clothing' || part === 'sheet' ? counted.reduce((k, m) => k + (m.looks.length || 1), 0) : counted.length;
      ok(`${label}, ${part}: the page's header is the pill's count`, stepWords(cx, part).startsWith(`${st.done} of ${st.of} `) && (!people.length || castLine(cx, part).startsWith(stepWords(cx, part))), [stepWords(cx, part), st]);
      ok(`${label}, ${part}: the page lists what the pill counts (a look in its person's card)`, items === st.of, [part, items, st.of, counted.map((m) => m.id)]);
    }
  }
  // Clothing: a person in looks wears the looks' clothing, their own wardrobe round is not counted beside them
  const cloth = structuredClone(s);
  const cleoRef = cloth.characters.find((x) => x.id === 'C01')!;
  cleoRef.wardrobe = { rounds: [{ id: 'r5-wardrobe', candidates: [{ id: 'look-a', path: 'cast/C01-maren/r5-wardrobe/a.png' }] }], pick: { candidateId: 'look-a' } } as never;
  const clc = castByKind(cloth, flowOf(cloth, []));
  const clothTiles = [...clc.groups.speaking.members, ...clc.groups.silent.members].filter((m) => !m.group).reduce((k, m) => k + (m.looks.length ? m.looks.filter((l) => l.tiles.some((t) => t.key === 'clothing')).length : 1), 0);
  ok('Clothing: the pill counts the clothing tiles of the rows, not a person\'s own round beside their looks', clc.stages.find((x) => x.key === 'clothing')!.of === clothTiles, [clc.stages.find((x) => x.key === 'clothing'), clothTiles]);

  const done = castKindState('sample-cast-done')!;
  const cd = castByKind(done, flowOf(done, []));
  ok('all done: every stage done, a look not listed at Voices or Elements', cd.stages.every((x) => x.done === x.of), cd.stages.map((x) => `${x.key} ${x.done}/${x.of}`));
  ok('all done: every counted member done', cd.all.filter((m) => !m.notUsed).every((m) => m.state === 'done'), cd.all.filter((m) => m.state !== 'done').map((m) => `${m.id} ${m.done}/${m.of}`));
}

/** A voice note that is a file path is never shown, a voice brought with a
 *  library character says where from, and a person of several records totals the spend of every ID. */
function reviewR3(): void {
  ok('a file path is not words', isFilePath('the preview cast/C01-edda/C02-edda-r1-3.mp3') && isFilePath('voices/cast/x.mp3') && isFilePath('/mnt/x/y'));
  ok('words are words', !isFilePath('warm, low, a little rough') && !isFilePath('option 3 · 1/2 speed') && wordsOnly('warm and low') === 'warm and low' && wordsOnly('cast/C01/a.mp3') === undefined);
  const edda = { id: 'C01', name: 'Edda', reused: true, reusedFrom: { title: 'The Tide Line' }, voice: { rounds: [], pick: { candidateId: 'preview' } } } as unknown as CharacterRef;
  const line = voiceDoneLine(edda, 'the preview cast/C01-edda/C02-edda-r1-3.mp3');
  ok('a reused voice: "Brought from The Tide Line", no path', line === 'Brought from The Tide Line', line);
  const own = { id: 'C02', name: 'Tobias', voice: { rounds: [], pick: { candidateId: '2' } } } as unknown as CharacterRef;
  ok('a voice made here: "Picked", and its note when it is words', voiceDoneLine(own, 'warm and low') === 'Picked · warm and low', voiceDoneLine(own, 'warm and low'));
  const rows = [
    { what: 'Guests wardrobe', details: { label: 'C06a r1-wardrobe' }, cost: { credits: 3 } },
    { what: 'Guests wardrobe', details: { label: 'C06b r1-wardrobe' }, cost: { credits: 4 } },
    { what: 'Maren face', details: { label: 'C01 r1-1' }, cost: { credits: 9 } },
    { what: 'C06a and C06b sheet', details: { label: 'C06a C06b r2-sheet' }, cost: { credits: 1 } },
  ];
  const g = memberRows(rows, ['C06', 'C06a-C06a', 'C06a', 'C06b-C06b', 'C06b'], 'Guests');
  ok('a group in looks: the rows of every look, each once', g.length === 3 && g.reduce((n, r) => n + r.cost.credits, 0) === 8, g.map((r) => r.details.label));
}

void main();
