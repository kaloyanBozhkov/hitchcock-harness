// npx tsx scripts/names-test.ts
// A character's name in every spelling (src/lib/person.ts, studio/tools/lib/person.py): a hyphen, small letters, an apostrophe, an accent, no
// Latin letter, and one name inside another ("lil jimmy jim-jam" beside "Jim"). First the studio's test_names.py, which carries a
// two-person scene through casting, the dialogue track, the mouth cues, a take with a stand-in Blender and the judge's pack; then that the app
// spells a name as the tools do, and what it reads of such a scene: the script and its ID table, each character's lines, a new line's
// speaker, the previz take's lines and who is in frame. Needs ffmpeg; with a Blender there, test_names.py builds a few scenes too. No network.
import { spawnSync } from 'node:child_process';
import { mkdir, mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';

let n = 0, bad = 0;
const eq = (name: string, got: unknown, want: unknown): void => { n++; if (JSON.stringify(got) !== JSON.stringify(want)) { bad++; console.error(`✗ ${name}: ${JSON.stringify(got)}, not ${JSON.stringify(want)}`); } };

const script = (a: string, b: string): string => `# x

## IDs

| what | IDs | this film |
|---|---|---|
| character | C01… | C01 ${a}, the first · C02 ${b} |

## Script

*v1, LOCKED 2026-12-26*

### S1 · The spoon · a plain colour

\`[1 s]\` A kitchen.
**${a.toUpperCase()}:** "Who took my spoon?"
**${b.toUpperCase()}:** "Not me."
**${a.toUpperCase()}** *(slowly)*: "Then who?"
`;

async function main(): Promise<void> {
  const { pythonBin } = await import('../src/server/config');
  const STUDIO = path.resolve('studio');
  const py = spawnSync(pythonBin(), [path.join(STUDIO, 'tools', 'blender', 'test_names.py'), '-v'], { cwd: STUDIO, env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' }, encoding: 'utf8' });
  if (py.status !== 0) { console.log(`${py.stdout}${py.stderr}`.slice(-4000)); throw new Error(`test_names.py failed (exit ${py.status})`); }

  const { findPerson, samePerson } = await import('../src/lib/person');
  const names = ['Lil Jimmy Jim-Jam', 'LIL_JIMMY_JIM_JAM', 'Jim', 'Jimmy', 'Zoë O’Hara', "ZOE O'HARA", 'Мая', 'maya', '小明', '小红', 'Jim 小', 'Straße', 'STRASSE', 'Jo-Jo', 'JO‑JO', 'jo jo', '3-piece pete', '', '!?', 'İnci', 'Σοφος'];
  const same = names.map((a) => names.map((b) => samePerson(a, b)));
  const theirs = spawnSync(pythonBin(), ['-c', 'import json, sys; sys.path.insert(0, sys.argv[1]); import person; n = json.loads(sys.argv[2]); print(json.dumps([[person.same(a, b) for b in n] for a in n]))',
    path.join(STUDIO, 'tools', 'lib'), JSON.stringify(names)], { encoding: 'utf8' });
  eq('the app and the tools take the same names for one', same, JSON.parse(theirs.stdout || 'null'));
  eq('the one written so comes before one with the same letters', ['JO-JO', 'JO JO', 'JO_JO', 'JOJO'].map((x) => findPerson(x, ['Jo-Jo', 'Jo Jo'], (p) => p)), ['Jo-Jo', 'Jo Jo', 'Jo Jo', undefined]);
  eq('two alike, and neither written so: nobody', [findPerson("jo'jo", ['Jo-Jo', 'Jo Jo'], (p) => p), findPerson('jo‑jo', ['Jo Jo', 'Jo-Jo'], (p) => p)], [undefined, 'Jo-Jo']);

  const { readScriptText } = await import('../src/server/films/read/script');
  const { parseScript, inFrameWords } = await import('../src/server/edit/plan');
  const { speakerIs } = await import('../src/components/lib/derive');
  const { SPEAKER_RE, scriptSpeakers } = await import('../src/lib/script-edit');
  const { previzParts } = await import('../src/components/edit/planned');
  const { sceneShots } = await import('../src/server/edit/placeScript');
  const { holdLine } = await import('../src/server/edit/takeHolds');
  for (const [a, b, ta, tb] of [['lil jimmy jim-jam', 'Jim', 'LIL_JIMMY_JIM_JAM', 'JIM'], ['Zoë O’Hara', 'Мая', 'ZOE_O_HARA', 'MAYA'], ["d'arcy", 'D Arcy-Smith', 'D_ARCY', 'D_ARCY_SMITH']]) {
    const md = script(a, b), info = readScriptText(md), plan = parseScript(md)!;
    eq(`${a}: the ID table`, [...info.names], [['C01', a], ['C02', b]]);
    const s = { characters: [{ id: 'C01', name: a }, { id: 'C02', name: b }] } as unknown as Parameters<typeof speakerIs>[0];
    eq(`${a}: whose line each is`, s.characters.map((c) => info.lines.filter((l) => speakerIs(s, c)(l.speaker)).map((l) => l.text)), [['Who took my spoon?', 'Then who?'], ['Not me.']]);
    const speakers = scriptSpeakers(md);
    eq(`${a}: who can say a new line`, [speakers, speakers.every((x) => SPEAKER_RE.test(x))], [[a.toUpperCase(), b.toUpperCase()], true]);
    eq(`${a}: offered before a first line`, scriptSpeakers(md.replace(/^\*\*.*$/gm, '')), [a.toUpperCase(), b.toUpperCase()]);
    eq(`${a}: in frame`, inFrameWords([ta, tb, 'TEA_CUP'], plan.names), `${a}, ${b}, the tea cup`);
    const lines = (x: string, y: string) => [x, y, x].map((who, i) => ({ who, text: ['Who took my spoon?', 'Not me.', 'Then who?'][i], t: [i, i + 1] as [number, number] }));
    for (const [x, y] of [[a.toUpperCase(), b.toUpperCase()], [ta, tb]]) {
      const got = previzParts(plan.scenes[0].items, { take: 1, lines: lines(x, y) });
      eq(`${a}: the previz take says ${x}`, 'parts' in got ? got.parts.map((p) => p.who) : got.why, [a, b, a].map((q) => q.toUpperCase()));
    }
    eq(`${a}: another speaker is another`, 'why' in previzParts(plan.scenes[0].items, { take: 1, lines: lines(b, a) }), true);
    eq(`${a}: a scene file's line`, sceneShots(`### SHOT 1: THE SPOON\nIn shot:\n- ${a.toUpperCase()} (to the lens): "Who took my spoon?"\n`)[0].lines, [{ who: a.toUpperCase(), text: 'Who took my spoon?' }]);
    eq(`${a}: a listed line without its speaker`, holdLine(`${a}: Not me.`), 'Not me.');
  }
  // two looks of one character: every line is hers, on each of her pages
  const table = (cell: string, rows: string): string => `# x\n\n## IDs\n\n| what | IDs | this film |\n|---|---|---|\n| character | C01… | ${cell} |\n\n## Script\n\n### S1 · x · y\n\n${rows}\n`;
  const people = (...xs: [string, string][]) => ({ characters: xs.map(([id, name]) => ({ id, name })) }) as unknown as Parameters<typeof speakerIs>[0];
  const has = (s: ReturnType<typeof people>, said: string[]) => s.characters.map((c) => said.filter((x) => speakerIs(s, c)(x)).length);
  eq('two looks of Ines', has(people(['C01', 'Ines'], ['C01a', 'Ines'], ['C02', 'Bruno']), ['INES', 'INES', 'INES', 'BRUNO']), [3, 3, 1]);
  // two people with the same letters stay two, wherever the app compares a name
  eq('Zoe and Zoë', has(people(['C01', 'Zoe'], ['C02', 'Zoë']), ['ZOE', 'ZOË', 'ZOË']), [1, 2]);
  const twins = parseScript(table('C01 Zoe · C02 Zoë', '**ZOE:** "Yes."\n**ZOË:** "No."'))!.scenes[0], took = (x: string, y: string) => ({ take: 1, lines: [{ who: x, text: 'Yes.', t: [0, 1] as [number, number] }, { who: y, text: 'No.', t: [1, 2] as [number, number] }] });
  eq('Zoe and Zoë: a take that has them swapped', ['parts' in previzParts(twins.items, took('ZOE', 'ZOË'), twins.cast), 'parts' in previzParts(twins.items, took('ZOË', 'ZOE'), twins.cast)], [true, false]);
  const { inShot } = await import('../src/components/edit/joinWords');
  eq('on screen: by the tag, and only the one', [inShot('LIL JIMMY JIM-JAM', ['LIL_JIMMY_JIM_JAM'], ['LIL JIMMY JIM-JAM', 'JIM']), inShot('JIM', ['LIL_JIMMY_JIM_JAM'], ['LIL JIMMY JIM-JAM', 'JIM']), inShot('ZOË', ['ZOE'], ['ZOE', 'ZOË'])], [true, false, false]);
  const { sameLines } = await import('../src/components/edit/layouts');
  eq('Zoe and Zoë: two takes, one with them swapped', sameLines({ n: 1, ...took('ZOE', 'ZOË') } as unknown as Parameters<typeof sameLines>[0], { n: 2, ...took('ZOË', 'ZOE') } as unknown as Parameters<typeof sameLines>[0]), false);
  eq('Боби and Bobi can both say a new line', scriptSpeakers(table('C01 Боби · C02 Bobi', '**БОБИ:** "Yes."')), ['БОБИ', 'BOBI']);
  eq('nobody called a crowd', scriptSpeakers(table('C01 MAREN · C02 a crowd of villagers', '')), ['MAREN']);
  eq('in frame: "the ferryman (no lines)"', inFrameWords(['FERRYMAN', 'THE_FERRYMAN'], parseScript(table('C01 the ferryman (no lines)', ''))!.names), 'the ferryman, the ferryman');
  const shot = (row: string, cast: string[] = []) => { const s = sceneShots(`### SHOT 1: X\nIn shot:\n- ${row}\n`, cast)[0]; return [s.lines.map((l) => l.who), s.what]; };
  eq('a sign is no speaker', shot('The sign on the door reads: "Closed"', ['Zoe']), [[], 'The sign on the door reads: "Closed"']);
  eq('a name of the cast in small letters is', [shot('lil jimmy jim-jam: "Hi"', ['lil jimmy jim-jam'])[0], shot('МАЯ: "Hi"')[0]], [['lil jimmy jim-jam'], ['МАЯ']]);

  eq('in frame: a table in capitals', inFrameWords(['MAREN', 'OLD_BAKER', 'D_ARCY', 'AI', '小明'], parseScript(table("C01 MAREN, the keeper · C02 OLD BAKER · C03 D'ARCY · C04 AI · C05 小明", ''))!.names), "Maren, Old Baker, D'Arcy, AI, 小明");
  eq('a sentence with a colon in it keeps its beginning', holdLine('Then I looked at the two of them again and said: Wait.'), 'Then I looked at the two of them again and said: Wait.');

  // a film's scene file, read with the names of its script
  const { readLiveFilm } = await import('../src/server/edit/placeFilm');
  const dir = await mkdtemp(path.join(tmpdir(), 'names-'));
  try {
    await mkdir(path.join(dir, 'generations', 'S1'), { recursive: true });
    await writeFile(path.join(dir, 'script.md'), script('lil jimmy jim-jam', 'Jim'));
    await writeFile(path.join(dir, 'generations', 'S1', 'S1-scene.md'), '### SHOT 1: THE SPOON\nIn shot:\n- lil jimmy jim-jam: "Who took my spoon?"\n- The sign reads: "Closed"\n');
    const film = { slug: 'the-film', repo: dir, dir, title: 'The film', show: (p: string) => `assets/films/the-film/${path.relative(dir, p)}` } as Parameters<typeof readLiveFilm>[0];
    eq('a scene file\'s lines, with the names of the film', (await readLiveFilm(film)).moments.map((m) => m.shots.map((s) => s.lines)), [[[{ who: 'lil jimmy jim-jam', text: 'Who took my spoon?' }]]]);
  } finally { await rm(dir, { recursive: true, force: true }); }

  const cn = script('小明', 'Jim'), who = { characters: [{ id: 'C01', name: '小明' }, { id: 'C02', name: 'Jim' }] } as unknown as Parameters<typeof speakerIs>[0];
  eq('小明: their lines', readScriptText(cn).lines.filter((l) => speakerIs(who, who.characters[0])(l.speaker)).length, 2);
  eq('小明: can say a new line', [scriptSpeakers(cn), SPEAKER_RE.test('小明')], [['小明', 'JIM'], true]);

  console.log(bad ? `\n${bad} of ${n} failed` : `\nnames: ${n} checks passed, ${/Ran \d+ tests?/.exec(py.stderr)?.[0] ?? ''} of test_names.py`);
  if (bad) process.exit(1);
}

main().catch((e: unknown) => { console.error(e); process.exit(1); });
