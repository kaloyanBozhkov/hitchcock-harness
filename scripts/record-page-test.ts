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
  const { parseSheet, RecordRefused } = await import('../src/server/record/sheet');
  const { recordView } = await import('../src/server/record/state');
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
  check('no list yet: the film by its title, and no list', JSON.stringify(await recordView('the-spoon')) === JSON.stringify({ film: { slug: 'the-spoon', title: 'The Spoon' }, rev: 0, sheet: null }));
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

  // ---- whatever the tool writes, the page reads
  const ODD: [string, string, string, string[]][] = [
    ['a line that is only a sound', SCRIPT.replace('"There it is."', '"[laughs]"'), SPEC.replace('"There it is."', '"[laughs]"'), []],
    ['a pick-up in other letters', SCRIPT.replace('### S7 ·', '### FIX-врата-S1.2 ·'), SPEC, []],
    ['a lettered scene and a part, no title, no place', SCRIPT.replace('### S1 · The lost spoon · L01 the kitchen', '### S2.1b').replace('### S7 · The yard', '### S12'), SPEC, []],
    ['a second look of one person, and two people with one name', SCRIPT.replace('C02 Agnes', 'C01a lil jimmy jim-jam, wet; C02 Agnes; C03 Agnes'), SPEC.replace("('V03', 'C01'", "('V03', 'C01a'"), ['--own', 'C01']],
    ['no ID table, and a name in other letters', SCRIPT.replace(/## IDs[\s\S]*?(?=## Script)/, '').replaceAll('AGNES', '小明'), SPEC, []],
    ['a voice direction and nothing to feel', SCRIPT, SPEC.replace("'worried', [\"Who", "'', [\"[softly] Who"), []],
  ];
  for (const [i, [what, script, spec, args]] of ODD.entries()) {
    film(`odd-${i}`); put(`odd-${i}`, 'script.md', script); put(`odd-${i}`, 'voices/spec.py', spec);
    const l = parseSheet(make(`odd-${i}`, ...args));
    check(`the page reads the tool's list: ${what}`, l?.scenes.length === 2 && l.scenes.flatMap((s) => s.lines).length === 3 && l.scenes.flatMap((s) => s.lines).every((x) => x.read !== ''), l);
  }
  const looks = (await recordView('odd-3')).sheet!;
  check('both looks of the owner\'s character are theirs', JSON.stringify(looks.characters.map((c) => [c.id, !!c.own])) === JSON.stringify([['C01', true], ['C02', false], ['C01a', true]]), looks.characters);
  put('odd-4', 'voices/cast.json', { C01: { voice_type: 'own' } });
  check('…also when only the film says so', (await recordView('odd-4')).sheet!.characters.find((c) => c.id === 'C01')?.own === true);

  // ---- the voices of its universe (universe.py voice), which the film starts with
  const { chooseSound, chooseWhose } = await import('../src/server/record/state');
  const universe = (voices: object) => { const f = path.join(root, 'assets/library/universes/sunny-bakery/universe.json'); mkdirSync(path.dirname(f), { recursive: true }); writeFileSync(f, JSON.stringify({ format: 1, id: 'sunny-bakery', name: 'Sunny Bakery', characters: ['agnes'], voices })); };
  const agnes = path.join(root, 'assets/library/models/agnes/meta.json');
  mkdirSync(path.dirname(agnes), { recursive: true });
  writeFileSync(agnes, JSON.stringify({ id: 'agnes', kind: 'model', name: 'Agnes', type: 'character', style: 'cute', made: '2026-12-31', tags: [], rounds: [{ n: 1, at: '2026-12-31T08:00:00Z', by: 'owner', asked: 'x' }], approvals: [] }));
  put('../../tools/voicebox/voices', 'voices.json', { gentleman: { name: 'Gentleman', file: 'gentleman.wav' } });
  film('at-home');
  put('at-home', 'brief.md', '# The Spoon\n\n- Title: The Spoon\n- Video: Blender, style cute\n- Project: Sunny Bakery\n');
  universe({ agnes: { voice: 'gentleman', how: 'studio' } });
  make('at-home');
  const who = async () => { const v = await recordView('at-home'); const c = v.sheet!.characters.find((x) => x.id === 'C02')!; return { rev: v.rev, ...c }; };
  let c02 = await who();
  check('the film has its universe\'s voice, the owner speaks it, and the page knows where it is from', c02.own === true && c02.as === 'gentleman' && c02.how === 'studio' && JSON.stringify(c02.home) === '{"universe":"Sunny Bakery","how":"studio","as":"gentleman","same":true}', c02);
  check('…and says nothing of it for one who has none there', (await recordView('at-home')).sheet!.characters[0].home === undefined);
  await chooseSound('at-home', { character: 'C02', how: 'raw', rev: c02.rev });
  c02 = await who();
  check('another edit in the film: only there, and the universe\'s stays to go back to', c02.how === 'raw' && c02.home?.same === undefined && c02.home?.how === 'studio', c02);
  await chooseWhose('at-home', { character: 'C02', whose: 'own', rev: c02.rev });
  make('at-home');
  c02 = await who();
  check('the owner\'s own voice is a choice as well: the next list leaves it', c02.as === undefined && c02.how === 'raw' && c02.home?.as === 'gentleman', c02);
  universe({ agnes: { voice: 'own', how: 'raw' } });
  check('the universe has the same by now', (await who()).home?.same === true);
  universe({ agnes: { voice: 'gone' } });
  check('a voice that is not there any more is none', (await who()).home === undefined);

  // ---- a list that is not one
  check('the tool\'s own list reads', !!parseSheet(made));
  const with_ = (f: (s: { characters: Record<string, unknown>[]; scenes: (Record<string, unknown> & { lines: Record<string, unknown>[] })[]; [k: string]: unknown }) => void) => { const s = structuredClone(made) as Parameters<typeof f>[0]; f(s); return s; };
  const BROKEN: [string, unknown][] = [
    ['nothing', null], ['a list', []], ['no scenes', with_((s) => { s.scenes = []; })], ['another version', with_((s) => { s.version = 2; })],
    ['a scene that is a path', with_((s) => { s.scenes[0].id = '../../../secret'; })], ['a place that is a path', with_((s) => { s.scenes[0].place = 'L01/../../..'; })],
    ['a line that is a path', with_((s) => { s.scenes[0].lines[0].id = 'V01/../../x'; })], ['a character that is a path', with_((s) => { s.characters[0].id = '../C01'; })],
    ['two lines with one id', with_((s) => { s.scenes[0].lines[1].id = 'V01'; })], ['a line of nobody', with_((s) => { s.scenes[0].lines[0].character = 'C09'; })],
    ['somebody in a scene who is not in the list', with_((s) => { s.scenes[0].people = ['C09']; })], ['words that are none', with_((s) => { s.scenes[0].lines[0].read = 7; })], ['nothing to read', with_((s) => { s.scenes[0].lines[0].read = ''; })],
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
