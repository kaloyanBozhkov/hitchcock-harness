// npm run story:test [-- <empty test root>]
// Builds a small film of its own under <root> and runs the story reader and the two story writes against it:
// a first save, an unchanged save, a save from a stale version (refused, then forced), a version Alma would
// write, and the settle. Then the script: a scene kept only under "## Earlier drafts" is read by no reader,
// and lines and directions added and cut on the Story page save as the next version, numbered again, told to Alma. Nothing is sent to Alma and no real film is read or written. Without a root it makes one
// in the temp folder (so a runner can run it) and deletes it after.
import { mkdtempSync, rmSync } from 'node:fs';
import { promises as fs } from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const own = !process.argv[2];
const root = own ? mkdtempSync(path.join(os.tmpdir(), 'story-test-')) : path.resolve(process.argv[2]);
if (own) process.on('exit', () => rmSync(root, { recursive: true, force: true }));
process.env.HARNESS_FILM_REPO = path.join(root, 'repo');
process.env.HARNESS_DIR = path.join(root, 'harness');
process.env.HARNESS_ALMA_DRYRUN = '1';

const FILM = 'test-film';
let bad = 0;
const check = (ok: boolean, what: string): void => { if (!ok) bad++; console.log(`${ok ? '✓' : '✗'} ${what}`); };

async function main(): Promise<void> {
  if (root.startsWith(path.resolve('studio'))) throw new Error('refusing: the test root must be a scratch folder');
  await fs.mkdir(root, { recursive: true });
  if ((await fs.readdir(root)).length) throw new Error(`refusing: ${root} is not empty`);
  const dir = path.join(process.env.HARNESS_FILM_REPO!, 'assets', 'films', FILM);
  await fs.mkdir(dir, { recursive: true });
  await fs.mkdir(process.env.HARNESS_DIR!, { recursive: true });
  await fs.writeFile(path.join(dir, 'brief.md'), '# Test Film\n');

  const { readStory } = await import('../src/server/films/read/story');
  const { saveStory, settleStory } = await import('../src/server/actions/story');
  const { Warnings } = await import('../src/server/films/util');
  const read = () => readStory({ dir, warn: new Warnings() });
  const refused = async (p: Promise<unknown>): Promise<number | undefined> => p.then(() => undefined, (e: { status?: number }) => e.status ?? 500);

  check((await read()) === undefined, 'no story folder reads as no story');
  const dry = await saveStory({ text: 'A man rings a bell.' }, FILM, { dryRun: true });
  check(dry.version === 'v1' && (await read()) === undefined, 'a dry run names v1 and writes nothing');
  check((await refused(saveStory({ text: '   ' }, FILM))) === 400, 'an empty story is refused');

  const a = await saveStory({ text: 'A man rings a bell.\r\n\r\n"Not yet," he says.  \n' }, FILM);
  let s = await read();
  check(a.version === 'v1' && s?.current === 'v1' && s.text === 'A man rings a bell.\n\n"Not yet," he says.\n' && s.versions[0].by === 'you', 'the first save is v1, yours, with line ends tidied');
  const same = await saveStory({ text: 'A man rings a bell.\n\n"Not yet," he says.', base: 'v1' }, FILM);
  check(same.unchanged === true && (await read())?.versions.length === 1, 'the same text again makes no new version');

  // Alma writes a version the way her recipe says: the next file, nothing else
  await fs.writeFile(path.join(dir, 'story', 'v2.md'), 'A ferryman rings a bell.\n\n"Not yet," he says.\n');
  s = await read();
  check(s?.current === 'v2' && s.versions[1].by === 'alma', 'a file Alma adds is the newest, marked hers');
  check((await refused(saveStory({ text: 'A man rings a big bell.', base: 'v1' }, FILM))) === 409, 'a save from v1 is refused once v2 exists');
  const forced = await saveStory({ text: 'A man rings a big bell.', base: 'v1', force: true }, FILM);
  s = await read();
  check(forced.version === 'v3' && s?.versions.map((v) => `${v.version}:${v.by}`).join(' ') === 'v1:you v2:alma v3:you', 'forced, it becomes v3; v1 and v2 stay');
  check((await fs.readFile(path.join(dir, 'story', 'v2.md'), 'utf8')).startsWith('A ferryman'), 'v2 is untouched');

  check((await refused(settleStory('v2', FILM))) === 409, 'settling an older version is refused');
  const dset = await settleStory('v3', FILM, { dryRun: true });
  check(!dset.notified && (await read())?.settled === undefined, 'a dry settle writes and sends nothing');
  const set = await settleStory('v3', FILM, { notify: false });
  s = await read();
  check(s?.settled?.version === 'v3' && /kind="story-settled" version="v3"/.test(set.message) && set.message.includes('assets/films/test-film/story/v3.md'), 'settled at v3; the line for Alma names the action and the file');
  await saveStory({ text: 'A man rings a very big bell.', base: 'v3' }, FILM);
  s = await read();
  check(s?.current === 'v4' && s.settled?.version === 'v3', 'a save after the settle is v4; the settle still names v3');

  await scriptLines(dir, refused);

  const log = await fs.readFile(path.join(process.env.HARNESS_DIR!, 'writes.log'), 'utf8');
  check(log.includes('assets/films/test-film/story/v1.md') && log.includes('settled.json'), 'every write is in the writes log');
  console.log(bad ? `\n${bad} failed` : '\nok');
  process.exit(bad ? 1 : 0);
}
// ---- the script: earlier drafts, rows added and cut
const ROWS = (s: string) => s;
const SCRIPT = ROWS(`# The Test: script

## IDs

| what | ID | this film |
|---|---|---|
| character | C01, C02… | C01 TOM, a private. C02 Sergeant HARRIS, his sergeant. C03 KARL, a Saxon. C04 the men (no lines) |
| location | L01… | L01 the trench |

## Script

*v2, draft. 2026-12-18: S6 merged into S5. v1, draft. 2026-12-18: the first draft.*

### S1 · Candles · L01 the trench
**TOM:** "Sarge! The Germans are lighting candles."
\`[2 s]\` A British trench at night.
**HARRIS:** "Keep your head down."
\`[3 s]\` Small lights go up one by one.

| generation | lines | words | action s | ≈ s | ends at |
|---|---|---|---|---|---|
| S1 | 2 | 10 | 5 | 9 | 0:09 |

### S2 · You no shoot · L01 the trench
**KARL** *(off)*: "Tommy! You no shoot, we no shoot!"
**HARRIS:** "Don't answer him."

| generation | lines | words | action s | ≈ s | ends at |
|---|---|---|---|---|---|
| S2 | 2 | 10 | 0 | 4 | 0:13 |

### S5 · Heads down · L01 the trench
\`[4 s]\` The next morning. The field is empty.

| generation | lines | words | action s | ≈ s | ends at |
|---|---|---|---|---|---|
| S5 | 0 | 0 | 4 | 4 | 0:17 |

### Timing (whole film)

Play order: S1, S2, S5.

## Earlier drafts

### v1 (2026-12-18, as sent)

*v1, draft. 2026-12-18: the first draft.*

### S1 · Candles · L01 the trench
**TOM:** "Sarge! The Germans are lighting candles."

### S5 · Back at the sandbags · L01 the trench
\`[4 s]\` The next morning.

### S6 · Merry Christmas · L02 the field
\`[2 s]\` Cut to the field.
**TOM** *(off)*: "Merry Christmas, Karl!"
**KARL** *(off)*: "Merry Christmas, Tom!"

### Timing (whole film)

Play order: S1, S6, S5.
`);

async function scriptLines(filmDir: string, refused: (p: Promise<unknown>) => Promise<number | undefined>): Promise<void> {
  const FILM2 = 'test-script';
  const dir = path.join(path.dirname(filmDir), FILM2);
  await fs.mkdir(dir, { recursive: true });
  await fs.writeFile(path.join(dir, 'brief.md'), '# The Test\n');
  const file = path.join(dir, 'script.md');
  await fs.writeFile(file, SCRIPT);
  const { readScriptText } = await import('../src/server/films/read/script');
  const { scriptScenes, sceneLocations } = await import('../src/components/lib/derive');
  const { parseScript } = await import('../src/server/edit/plan');
  const { playOrder } = await import('../src/components/edit/filmOrder');
  const lib = await import('../src/lib/script-edit');
  const { saveScript } = await import('../src/server/actions/script');
  const { savedEditChip } = await import('../src/components/data/unsavedEdits');
  type State = Parameters<typeof scriptScenes>[0];
  const scenesOf = (md: string) => { const info = readScriptText(md); return scriptScenes({ scenes: [], script: { versions: info.versions, current: info.current, lines: info.lines, markdown: md } } as unknown as State); };
  const ids = (md: string) => scenesOf(md).map((x) => x.id).join(' ');

  // 1. the fault: v1's S6, kept only under "## Earlier drafts", is in no reader's current script
  check(ids(SCRIPT) === 'S1 S2 S5', `the Story page's scenes are the current draft's only, no S6 (${ids(SCRIPT)})`);
  check(!('S6' in sceneLocations(SCRIPT)), 'no location is read for the earlier draft\'s S6');
  check(!readScriptText(SCRIPT).lines.some((l) => l.sceneId === 'S6') && readScriptText(SCRIPT).lines.length === 4, 'the reader\'s spoken lines are the current draft\'s four');
  check(parseScript(SCRIPT)?.scenes.map((x) => x.id).join(' ') === 'S1 S2 S5', 'the planned parts read S1 S2 S5');
  check(playOrder(SCRIPT, ['S1', 'S2', 'S5', 'S6'], []).slice(0, 3).join(' ') === 'S1 S2 S5', 'the play order is the current draft\'s, not v1\'s');
  check(lib.scriptSpeakers(SCRIPT).join(' ') === 'TOM HARRIS KARL', `the speakers offered for a new line: ${lib.scriptSpeakers(SCRIPT).join(' ')}`);

  const base = () => fs.readFile(file, 'utf8').then((md) => ({ md, base: { version: lib.currentVersion(md)?.version, fingerprint: lib.fingerprint(md) } }));
  const rowsOf = (md: string, sc: string) => lib.scriptRows(md).filter((r) => r.scene === sc).map((r) => `${r.kind === 'line' ? `L${r.n}:${r.speaker}` : `D${r.n}:${r.seconds}`}`).join(' ');
  const lineIds = (md: string) => readScriptText(md).lines.map((l) => `${l.id}:${l.sceneId}`).join(' ');

  // 2. a new line in S2, between its two lines; a new direction at S1's end
  let b = await base();
  const r1 = await saveScript({ edits: [
    { scene: 'S2', index: 1, kind: 'line', op: 'add', old: 'Tommy! You no shoot, we no shoot!', new: 'Tommy! Hey, Tommy!', speaker: 'KARL' },
    { scene: 'S1', index: 4, kind: 'action', op: 'add', old: 'Small lights go up one by one.', new: 'Then the singing starts.' },
  ], base: b.base }, FILM2, { notify: false });
  let md = await fs.readFile(file, 'utf8');
  check(r1.version === 'v3' && lib.currentVersion(md)?.version === 'v3', 'the adds save as v3');
  check(rowsOf(md, 'S2') === 'L1:KARL L2:KARL L3:HARRIS', `S2's lines are numbered again: ${rowsOf(md, 'S2')}`);
  check(md.includes('**KARL:** "Tommy! Hey, Tommy!"\n**HARRIS:** "Don\'t answer him."'), 'the new line is written as the kit writes a line, in its place');
  check(rowsOf(md, 'S1') === 'L1:TOM D1:2 L2:HARRIS D2:3 D3:2' && md.includes('`[3 s]` Small lights go up one by one.\n`[2 s]` Then the singing starts.'), `the new direction ends S1, 2 s: ${rowsOf(md, 'S1')}`);
  check(lineIds(md) === 'L01:S1 L02:S1 L03:S2 L04:S2 L05:S2', `the spoken lines are L01… again across the film: ${lineIds(md)}`);
  check(ids(md) === 'S1 S2 S5' && lib.earlierText(md, 'v2') !== undefined, 'v2 is kept under Earlier drafts and is not read as the current draft');
  check(/S2 line 2 \(KARL\), new: "Tommy! Hey, Tommy!"/.test(r1.message) && /S1 direction 3 \(2 s\), new: "Then the singing starts."/.test(r1.message) && /kind="script-edited" version="v3" from="v2"/.test(r1.message), 'Alma\'s note names each new row with its scene and place');
  check(/Rows were added or cut/.test(r1.message) && /What each wants/.test(r1.message), 'Alma\'s note says rows moved and what is hers to bring in line');
  check(/the user's edit on the Story page, word for word: S2 line 2 \(KARL\), new: "Tommy! Hey, Tommy!"/.test(lib.versionNote(md)?.text ?? ''), 'the version note says the new line word for word');

  // 3. a line and a direction cut, with a word edit on another row, in one save
  b = await base();
  const r2 = await saveScript({ edits: [
    { scene: 'S1', index: 2, kind: 'line', op: 'cut', old: 'Keep your head down.', new: '' },
    { scene: 'S1', index: 1, kind: 'action', op: 'cut', old: 'A British trench at night.', new: '' },
    { scene: 'S2', index: 2, kind: 'line', old: "Don't answer him.", new: "Don't you answer him." },
  ], base: b.base }, FILM2, { notify: false });
  md = await fs.readFile(file, 'utf8');
  check(r2.version === 'v4' && rowsOf(md, 'S1') === 'L1:TOM D1:3 D2:2', `the cuts save as v4, S1 numbered again: ${rowsOf(md, 'S1')}`);
  check(!lib.scriptRows(md).some((r) => r.words === 'Keep your head down.') && lib.earlierText(md, 'v3')?.includes('Keep your head down') === true, 'the cut line is gone from the draft and kept in v3');
  check(lineIds(md) === 'L01:S1 L02:S2 L03:S2 L04:S2', `the spoken lines after the cut: ${lineIds(md)}`);
  check(/S1 line 2 \(HARRIS\), cut: "Keep your head down."/.test(r2.message) && /S1 direction 1, cut: "A British trench at night."/.test(r2.message) && /S2 line 3: "Don't you answer him." \(was "Don't answer him."\)/.test(r2.message), 'Alma\'s note names each cut row by its place in v3, and the word edit by its place');
  const chip = savedEditChip('script', 'assets/films/test-script/script.md', r2.version, r2.changes);
  check(/S1 line 2 \(HARRIS\), cut: "Keep your head down."/.test(chip.ref ?? '') && /added or cut/.test(chip.ref ?? ''), 'a save that goes with a message tells Alma the same in its chip');

  // 4. refused: a row cut and edited at once; a new line with no speaker; an add whose row above is gone
  b = await base();
  check((await refused(saveScript({ edits: [{ scene: 'S2', index: 0, kind: 'line', op: 'cut', old: 'Tommy! You no shoot, we no shoot!', new: '' }, { scene: 'S2', index: 0, kind: 'line', old: 'Tommy! You no shoot, we no shoot!', new: 'Tommy!' }], base: b.base }, FILM2, { notify: false }))) === 400, 'a row cut and edited in one save is refused');
  check((await refused(saveScript({ edits: [{ scene: 'S2', index: 0, kind: 'line', op: 'add', old: '', new: 'Hello.', speaker: '' }], base: b.base }, FILM2, { notify: false }))) === 400, 'a new line without its speaker is refused');
  check(lib.checkEdits(b.md, [{ scene: 'S2', index: 1, kind: 'line', op: 'add', old: 'words no row has', new: 'x', speaker: 'TOM' }])[0].status === 'gone', 'a new row whose row above is no longer there has no place');
  // the rows above it moved (Alma added one): the new row follows the words of the row it goes after
  const moved = b.md.replace('**TOM:** "Sarge! The Germans are lighting candles."', '**TOM:** "Sarge!"\n**TOM:** "Sarge! The Germans are lighting candles."');
  check(lib.checkEdits(moved, [{ scene: 'S1', index: 1, kind: 'action', op: 'add', old: 'Sarge! The Germans are lighting candles.', new: 'x' }])[0].index === 2, 'a new row follows its row when rows above it moved');

  // 5. after the lock nothing is added or cut
  await fs.writeFile(file, md.replace(/^\*v4, draft\./m, '*v4, LOCKED by the user on 2026-12-18 ("Lock script v4.").'));
  b = await base();
  check((await refused(saveScript({ edits: [{ scene: 'S5', index: 1, kind: 'action', op: 'add', old: 'The next morning. The field is empty.', new: 'Silence.' }], base: b.base }, FILM2, { notify: false }))) === 409, 'a locked script takes no new row');
  check((await refused(saveScript({ edits: [{ scene: 'S5', index: 0, kind: 'action', op: 'cut', old: 'The next morning. The field is empty.', new: '' }], base: b.base }, FILM2, { notify: false }))) === 409, 'a locked script takes no cut');
}

void main().catch((e) => { console.error(e); process.exit(1); });
