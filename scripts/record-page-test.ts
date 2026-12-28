// npx tsx scripts/record-page-test.ts
// The record page's reading of its list (#218, src/server/record/sheet.ts) on made-up films in a temp folder, the list made by
// the studio's own record_page.py: scenes and lines in order, who is in the owner's voice, the pictures found by id (the
// picked background, a character from the front), a script or lines' table that changed since; no list, a broken one, one
// with a path in it, a film that is not on Blender or not there, each in words. What the tool does by itself is tested in
// studio/tools/voices/test_record_page.py (fal-voices-test.ts). The temp folder is deleted after.
import { spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, readFileSync, realpathSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const root = realpathSync(mkdtempSync(path.join(os.tmpdir(), 'record-page-test-')));
const films = path.join(root, 'assets', 'films');
Object.assign(process.env, { HARNESS_FILM_REPO: root, HARNESS_DRIVE_ROOT: path.join(root, 'assets'), HARNESS_LIBRARY: path.join(root, 'assets', 'library'), HARNESS_DIR: path.join(root, 'harness'), HARNESS_ALMA_DRYRUN: '1' });
delete process.env.MOCK;

let checks = 0;
function check(what: string, ok: boolean, got?: unknown): void {
  checks++;
  if (!ok) { console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got).slice(0, 900)}`}`); throw new Error(`failed: ${what}`); }
  console.log(`ok · ${what}`);
}

const SCRIPT = `# The Spoon

## IDs

| what | IDs | this film |
|---|---|---|
| character | C01… | C01 lil jimmy jim-jam; C02 Agnes |

## Script

### S1 · The lost spoon · L01 the kitchen
\`[1 s]\` Rain outside.
**LIL JIMMY JIM-JAM:** "Who has my spoon?"
**AGNES:** "Not me. (beat) Never."

### S7 · The yard
**LIL JIMMY JIM-JAM:** "There it is."
`;
const SPEC = `LINES = [
 ('V01', 'C01', 'worried', ["Who has my spoon?"]),
 ('V02', 'C02', 'dry', ["Not me.", "Never."]),
 ('V03', 'C01', '', ["There it is."]),
]
`;

async function main(): Promise<void> {
  const { pythonBin } = await import('../src/server/config');
  const { parseSheet, recordView, RecordRefused } = await import('../src/server/record/sheet');
  const put = (slug: string, rel: string, data: string | object): string => { const f = path.join(films, slug, rel); mkdirSync(path.dirname(f), { recursive: true }); writeFileSync(f, typeof data === 'string' ? data : JSON.stringify(data)); return f; };
  const film = (slug: string, video = 'Blender, style cute') => { put(slug, 'brief.md', `# The Spoon\n\n- Title: The Spoon\n- Video: ${video}\n`); put(slug, 'script.md', SCRIPT); put(slug, 'voices/spec.py', SPEC); };
  const make = (slug: string, ...args: string[]) => {
    const r = spawnSync(pythonBin(), [path.resolve('studio/tools/voices/record_page.py'), 'make', '--film', path.join(films, slug), ...args], { encoding: 'utf8' });
    if (r.status !== 0) throw new Error(`record_page.py: ${r.stdout}${r.stderr}`);
    return JSON.parse(readFileSync(path.join(films, slug, 'voices/record/sheet.json'), 'utf8')) as Record<string, unknown>;
  };
  const refused = async (slug: string) => recordView(slug).then(() => undefined, (e: unknown) => (e instanceof RecordRefused ? { status: e.status, said: e.message } : { status: 0, said: String(e) }));

  // ---- a film with a list
  film('the-spoon');
  mkdirSync(path.join(films, 'the-spoon', 'generations', 'S7'), { recursive: true });
  put('the-spoon', 'harness/scene-names.json', { S7: 'S2.1' });
  check('no list yet: the film by its title, and no list', JSON.stringify(await recordView('the-spoon')) === JSON.stringify({ film: { slug: 'the-spoon', title: 'The Spoon' }, sheet: null }));
  const made = make('the-spoon', '--own', 'C01');
  const plain = (await recordView('the-spoon')).sheet!;
  check('every scene and line, in the script\'s order, a scene under its shown name', JSON.stringify(plain.scenes.map((s) => [s.label, s.title, s.happens, s.people, s.lines.map((l) => l.id)])) === JSON.stringify([['S1', 'The lost spoon', 'Rain outside.', ['C01', 'C02'], ['V01', 'V02']], ['S2.1', 'The yard', '', ['C01'], ['V03']]]), plain.scenes);
  check('…the words with their pause, and what is said', plain.scenes[0].lines[1].read === 'Not me. (beat) Never.' && plain.scenes[0].lines[1].words === 'Not me. Never.' && plain.scenes[0].lines[1].feeling === 'dry');
  check('…who is in the owner\'s voice, no picture where there is none, nothing changed', JSON.stringify(plain.characters.map((c) => [c.name, c.own, c.picture])) === JSON.stringify([['lil jimmy jim-jam', true, null], ['Agnes', null, null]]) && plain.scenes.every((s) => !s.picture) && !plain.changed, plain);

  put('the-spoon', 'locations/L01-kitchen/L01-kitchen-pick-a.png', 'x');
  put('the-spoon', 'cast/C01-jimmy/model/v2/model.json', {});
  put('the-spoon', 'cast/C01-jimmy/model/v2/front.png', 'x');
  put('the-spoon', 'blender/cast.json', { cast: { JIMMY: { cid: 'C01', version: 2 } } });
  put('the-spoon', 'voices/cast.json', { C02: { name: 'Agnes', voice_type: 'own' } });
  const now = (await recordView('the-spoon')).sheet!;
  check('the picked background and the character from the front, as the media route takes them', now.scenes[0].picture === 'assets/films/the-spoon/locations/L01-kitchen/L01-kitchen-pick-a.png' && !now.scenes[1].picture && now.characters[0].picture === 'assets/films/the-spoon/cast/C01-jimmy/model/v2/front.png', now);
  check('a character marked as own in the film is the owner\'s', now.characters[1].own === true, now);

  put('the-spoon', 'script.md', `${SCRIPT}\n`);
  check('another script: said', (await recordView('the-spoon')).sheet?.changed === true);
  put('the-spoon', 'script.md', SCRIPT);
  put('the-spoon', 'voices/spec.py', `${SPEC}\n`);
  check('another lines\' table: said', (await recordView('the-spoon')).sheet?.changed === true);

  // ---- a list that is not one
  check('the tool\'s own list reads', !!parseSheet(made));
  const with_ = (f: (s: { characters: Record<string, unknown>[]; scenes: (Record<string, unknown> & { lines: Record<string, unknown>[] })[]; [k: string]: unknown }) => void) => { const s = structuredClone(made) as Parameters<typeof f>[0]; f(s); return s; };
  const BROKEN: [string, unknown][] = [
    ['nothing', null], ['a list', []], ['no scenes', with_((s) => { s.scenes = []; })], ['another version', with_((s) => { s.version = 2; })],
    ['a scene that is a path', with_((s) => { s.scenes[0].id = '../../../secret'; })], ['a place that is a path', with_((s) => { s.scenes[0].place = 'L01/../../..'; })],
    ['a line that is a path', with_((s) => { s.scenes[0].lines[0].id = 'V01/../../x'; })], ['a character that is a path', with_((s) => { s.characters[0].id = '../C01'; })],
    ['two lines with one id', with_((s) => { s.scenes[0].lines[1].id = 'V01'; })], ['a line of nobody', with_((s) => { s.scenes[0].lines[0].character = 'C09'; })],
    ['somebody in a scene who is not in the list', with_((s) => { s.scenes[0].people = ['C09']; })], ['words that are none', with_((s) => { s.scenes[0].lines[0].read = 7; })],
  ];
  for (const [what, raw] of BROKEN) check(`not a list: ${what}`, parseSheet(raw) === undefined);
  const sneaky = parseSheet(with_((s) => { s.scenes[0].picture = '../../../../etc/passwd.png'; s.characters[0].picture = '/etc/x.png'; }));
  check('a picture named in the list counts for nothing', !!sneaky && !JSON.stringify([sneaky.characters, sneaky.scenes]).includes('etc'), sneaky);

  for (const text of ['{"version": 1, "scenes": [', JSON.stringify(BROKEN[4][1])]) {
    put('the-spoon', 'voices/record/sheet.json', text);
    const r = await refused('the-spoon');
    check('a broken list: said in a sentence, with no path', r?.status === 422 && r.said === 'The list of lines of The Spoon can’t be read. Ask for it to be made again: the link stays the same.', r);
  }

  // ---- no film for it
  film('the-old-way', 'Higgsfield');
  check('a film that is not on Blender', (await refused('the-old-way'))?.status === 409);
  for (const slug of ['nobody', '../the-spoon', '..', '', 'The-Spoon']) check(`no such film: "${slug}"`, (await refused(slug))?.status === 404);
  console.log(`\n${checks} checks passed`);
}

main().then(() => rmSync(root, { recursive: true, force: true }), (e: unknown) => { rmSync(root, { recursive: true, force: true }); console.error(e); process.exit(1); });
