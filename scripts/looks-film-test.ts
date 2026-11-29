// npx tsx scripts/looks-film-test.ts
// A made-up film written exactly as the rules and the templates say (studio/flow "Flow v3.4 - 1 Setup and story" step 4,
// "2 Characters" steps 24, 45 and 57 to 63, "3 Voices and video elements" step 19, "4 Locations and props" steps 7 and
// the inside/outside rule, "6 Scene prompts" step 11; studio/templates/brief.md, script.md, elements.json,
// generation/scene.md), read back with the app's own readers and the Cast board's grouping (castByKind):
// - a speaking character with two looks, each in its own folder under the look's ID (cast/C01a-ines-wet/,
//   cast/C01b-ines-night/), its picture copied to pick.png, an image element under the look's ID in elements.json,
//   a taste.md row "C01a sheet (wet)" approved; a third look named in a scene file with no folder yet
// - a silent character marked "(no lines)" in the script's ID table and in the brief
// - a prop with its picked picture copied to pick.png beside its round
// - an object seen from inside and outside: props/P02-ferry/ and the place it is inside, locations/L02-ferry/
// Checks: one person with the looks under it, the looks' names, scenes, files and states; the silent one in the second
// box; the prop's picture and its earlier one; the object's inside; every ID of the look finds its person.
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const root = mkdtempSync(path.join(os.tmpdir(), 'looks-film-test-'));
process.env.HARNESS_DIR = path.join(root, 'harness');
process.env.HARNESS_ALMA_DRYRUN = '1';
let checks = 0, bad = 0;
const ok = (what: string, cond: boolean, got?: unknown): void => {
  checks++;
  if (!cond) { bad++; console.log(`✗ ${what}${got === undefined ? '' : ` · ${JSON.stringify(got).slice(0, 500)}`}`); }
};

const PNG = Buffer.from('89504e470d0a1a0a0000000d4948445200000001000000010806000000', 'hex');
const png = (tag: string) => Buffer.concat([PNG, Buffer.from(tag)]);

async function main(): Promise<void> {
  const repo = path.join(root, 'studio');
  const folder = path.join(repo, 'assets', 'films', 'harbour-bell');
  const put = (rel: string, body: string | Buffer = PNG) => {
    mkdirSync(path.dirname(path.join(folder, rel)), { recursive: true });
    writeFileSync(path.join(folder, rel), body);
  };
  mkdirSync(process.env.HARNESS_DIR!, { recursive: true });

  // brief.md, as templates/brief.md writes it
  put('brief.md', `# The Harbour Bell (working title; the folder is harbour-bell)

Started 2026-11-29. Film Flow v3.4: Seedance 2.5 video built from character video elements; every paid job on Higgsfield through the \`higgsfield\` MCP server.

- Title: The Harbour Bell
- Code: THB (Higgsfield element and upload names start with \`THB-\`)
- Aspect ratio: 9:16
- Budget: 2000 credits (the setup default)

**Premise:** A girl rows out in a storm to ring the harbour bell that no one else will.

## Cast (working names until the user names them)
- **C01 Ines**, the harbourmaster's daughter, in S1 to S3.
  **Locked 2026-11-29: face r1-1 (cast/C01-ines/pick-face.png), sheet r3-1 (cast/C01-ines/pick.png; element THB-C01-Ines-v1).**
  **Looks** (every change of look in the story, listed at the lock and again as each scene's references are chosen): C01a soaked through, first in S2, in S2; folder cast/C01a-ines-wet/, picked 2026-11-29. C01b in her night coat, first in S3, in S3; folder cast/C01b-ines-night/, picked 2026-11-29. C01c with the bell rope burn, first in S3, in S3; no folder yet.
- **C02 The ferryman** (no lines), who watches from the quay in S1 and S3.

## Locations
- **L01 the quay**: wet stone, a lamp post. Master: locations/L01-quay/L01-quay-pick.png.
- **L02 the ferry**: the inside of the ferry's cabin. Master: locations/L02-ferry/L02-ferry-pick.png.

## Props (image references)
- **P01 the lantern**: a brass storm lantern, about a forearm tall. Reference: props/P01-lantern/P01-lantern-v1.png, the picked one copied to props/P01-lantern/pick.png.
- **P02 the ferry, seen from inside and outside**: a squat wooden ferry with a cabin, two round windows a side. Inside references: locations/L02-ferry/; outside references: props/P02-ferry/pick.png.
`);

  // script.md, as templates/script.md writes it: the ID table's last column holds the film's entries
  put('script.md', `# The Harbour Bell: script

## IDs (an ID never changes and is never reused; a cut shot leaves a gap)

| what | ID | example |
|---|---|---|
| character | C01, C02…; one character in two forms keeps its number with a letter | C01 Ines; C01a Ines, wet; C01b Ines, night; C02 The ferryman (no lines) |
| location | L01, L02… | L01 the quay; L02 the ferry |
| prop | P01, P02… | P01 the lantern; P02 the ferry |

## Script

*v1, LOCKED by the user on 2026-11-29.*

### S1 · The storm · L01 the quay
\`[2 s]\` INES runs down the quay with the lantern. THE FERRYMAN watches.
**INES:** "Somebody has to ring it."

### S2 · Across · L02 the ferry
\`[2 s]\` INES, soaked through, holds the lantern up in the cabin.
**INES:** "Almost there."

### S3 · The bell · L01 the quay
\`[2 s]\` INES in her night coat pulls the bell rope.
**INES:** "There."
`);

  // the speaking character: face, clothing and sheet rounds, each pick a byte copy of its candidate (step 45)
  put('cast/C01-ines/r1-faces/C01-ines-r1-1.png', png('f1'));
  put('cast/C01-ines/r1-faces/C01-ines-r1-2.png', png('f2'));
  put('cast/C01-ines/pick-face.png', png('f1'));
  put('cast/C01-ines/r2-wardrobe/C01-ines-r2-1.png', png('w1'));
  put('cast/C01-ines/pick-wardrobe.png', png('w1'));
  put('cast/C01-ines/r3-sheet/C01-ines-r3-1.png', png('s1'));
  put('cast/C01-ines/pick.png', png('s1'));
  // the looks (steps 58 and 61): the look's own folder, its round r<n>-sheet/C0Na-r<n>-1.png with its prompts.json, and
  // the picked picture copied to the folder's pick.png
  put('cast/C01a-ines-wet/r1-sheet/C01a-r1-1.png', png('a1'));
  put('cast/C01a-ines-wet/r1-sheet/prompts.json', JSON.stringify({ 'C01a-r1-1': { prompt: 'the same woman, soaked through', job: 'job-a' } }));
  put('cast/C01a-ines-wet/pick.png', png('a1'));
  put('cast/C01b-ines-night/r1-sheet/C01b-r1-1.png', png('b1'));
  put('cast/C01b-ines-night/r1-sheet/prompts.json', JSON.stringify({ 'C01b-r1-1': { prompt: 'the same woman in a night coat', job: 'job-b' } }));
  put('cast/C01b-ines-night/pick.png', png('b1'));
  // the person's voice and video element (3 Voices and video elements)
  put('voices/cast.json', JSON.stringify({ C01: { name: 'Ines', source: 'preset voice', preview: 'voices/options/C01-ines-r1-1.mp3' } }));
  put('voices/options/C01-ines-r1-1.mp3', 'mp3');
  put('elements/C01/takes/take1/E-C01-take1-480p.mp4', 'mp4');
  put('elements/C01/takes/take1/E-C01-take1-1080p.mp4', 'mp4');
  // the silent character: a face, clothing and its sheet, no voice
  put('cast/C02-ferryman/r1-faces/C02-ferryman-r1-1.png', png('g1'));
  put('cast/C02-ferryman/pick-face.png', png('g1'));
  put('cast/C02-ferryman/r2-wardrobe/C02-ferryman-r2-1.png', png('gw'));
  put('cast/C02-ferryman/pick-wardrobe.png', png('gw'));
  put('cast/C02-ferryman/pick.png', png('gs'));

  // elements.json, as templates/elements.json writes it: the looks' entries under their own IDs (step 62)
  put('elements.json', JSON.stringify({
    elements: {
      C01: { name: 'THB-C01-Ines-v1', id: 'el-c01', media_id: 'media-c01', source: 'cast/C01-ines/pick.png',
        video_element: { draft_file: 'elements/C01/takes/take1/E-C01-take1-480p.mp4', final_file: 'elements/C01/takes/take1/E-C01-take1-1080p.mp4' } },
      C01a: { name: 'THB-C01a-Ines-wet-v1', look: 'soaked through; first in S2', id: 'el-c01a', media_id: 'media-c01a', source: 'cast/C01a-ines-wet/pick.png' },
      C01b: { name: 'THB-C01b-Ines-night-v1', look: 'in her night coat; first in S3', id: 'el-c01b', media_id: 'media-c01b', source: 'cast/C01b-ines-night/pick.png' },
      C02: { name: 'THB-C02-Ferryman-v1', id: 'el-c02', media_id: 'media-c02', source: 'cast/C02-ferryman/pick.png' },
    },
  }, null, 1));

  // the places: the quay, and the ferry's inside under the prop folder's name (4 Locations and props)
  put('locations/L01-quay/L01-quay-pick.png', png('q'));
  put('locations/L01-quay/L01-quay-front-v1.png', png('qf'));
  put('locations/L02-ferry/L02-ferry-pick.png', png('i'));
  put('locations/L02-ferry/L02-ferry-front-v1.png', png('if'));
  put('locations/L02-ferry/L02-ferry-back-v1.png', png('ib'));
  // the props: the lantern's round and its pick copied to pick.png; the ferry's outside
  put('props/P01-lantern/r1/P01-lantern-r1-1.png', png('l1'));
  put('props/P01-lantern/r1/P01-lantern-r1-2.png', png('l2-longer'));
  put('props/P01-lantern/pick.png', png('l2-longer'));
  put('props/P02-ferry/pick.png', png('o'));

  // the scene files, as templates/generation/scene.md writes their Characters and Props lines (6 Scene prompts, step 11)
  put('generations/S1/S1-scene.md', '# S1 · The storm\n\n**Characters:** INES (C01), FERRYMAN (C02)  \n**Props:** P01 the lantern  \n');
  put('generations/S2/S2-scene.md', '# S2 · Across\n\n**Characters:** INES (C01a: the look worn from this scene on)  \n**Props:** P01 the lantern, P02 the ferry  \n');
  put('generations/S3/S3-scene.md', '# S3 · The bell\n\n**Characters:** INES (C01b: the look worn from this scene on; C01c from shot 3), FERRYMAN (C02)  \n**Props:** none  \n');

  // taste.md at the studio root: the picks, a look's row with its ID and "sheet" in its choice and "approved" in its pick
  const row = (choice: string, pick: string) => `| 2026-11-29 | The Harbour Bell | ${choice} | r1 | ${pick} | yes | ${pick} | yes | |`;
  writeFileSync(path.join(repo, 'taste.md'), ['# The user\'s picks', '', '## The record', '',
    '| Date | Film | Choice | The candidates | The pick | The user\'s words | Predicted | Right? | What it says |', '|---|---|---|---|---|---|---|---|---|',
    row('C01 face', 'r1-1'), row('C01 wardrobe', 'r2-1'), row('C01 sheet', 'approved'),
    row('C01a sheet (wet)', 'approved'), row('C01b sheet (night)', 'approved'),
    row('C02 face', 'r1-1'), row('C02 wardrobe', 'r2-1'), row('C02 sheet', 'approved'), ''].join('\n'));

  const { buildFilmState } = await import('../src/server/films/state');
  const { flowOf } = await import('../src/components/lib/flow');
  const { castByKind, memberOf } = await import('../src/components/lib/castKinds');
  const film = { slug: 'harbour-bell', title: 'The Harbour Bell', folder, repo, flow: 'video-driven', status: 'in-progress', more: { deliveryFolders: [] } } as never;
  const s = await buildFilmState(film);
  const cast = castByKind(s, flowOf(s, []));

  ok('the characters read: the person, the two looks from their folders, the silent one', s.characters.map((c) => c.id).join() === 'C01,C01a,C01b,C02', s.characters.map((c) => c.id));
  const look = (id: string) => s.characters.find((c) => c.id === id);
  ok('a look\'s sheet is its own folder\'s pick.png', look('C01a')?.sheet?.path === 'cast/C01a-ines-wet/pick.png' && look('C01b')?.sheet?.path === 'cast/C01b-ines-night/pick.png', [look('C01a')?.sheet, look('C01b')?.sheet]);
  ok('a look\'s taste row "C01a sheet (wet)" approved is its sheet approved', look('C01a')?.sheet?.approved === true && look('C01b')?.sheet?.approved === true);
  ok('a look\'s entry under its ID in elements.json is its image element', look('C01a')?.imageElement === true && look('C01b')?.imageElement === true);
  ok('the silent one is read as silent from "(no lines)"', look('C02')?.silent === true, look('C02'));
  ok('the scene files name the IDs', s.scenes.find((x) => x.id === 'S2')?.names?.includes('C01a') === true && s.scenes.find((x) => x.id === 'S3')?.names?.includes('C01b') === true, s.scenes.map((x) => [x.id, x.names]));

  const speaking = cast.groups.speaking.members;
  ok('one speaking person, the looks under her', speaking.length === 1 && speaking[0].id === 'C01' && speaking[0].name === 'Ines', speaking.map((m) => [m.id, m.name]));
  const ines = speaking[0];
  ok('her looks in film order: C01a, C01b, then C01c to make', ines.looks.map((l) => l.id).join() === 'C01a,C01b,C01c', ines.looks.map((l) => l.id));
  const [wet, night, burn] = ines.looks;
  ok('each look\'s name is its own words', wet.name === 'Wet' && night.name === 'Night', [wet.name, night.name]);
  ok('each look\'s scenes are the scene files that name its ID', wet.scenes.join() === 'S2' && night.scenes.join() === 'S3' && burn.scenes.join() === 'S3', [wet.scenes, night.scenes, burn.scenes]);
  ok('a picked look is picked: its clothing, its sheet and its image element done', wet.state === 'picked' && night.state === 'picked' && wet.tiles.every((t) => t.mark === 'done'), wet.tiles);
  ok('a look\'s sheet tile shows its pick.png', wet.tiles.find((t) => t.key === 'sheet')?.path === 'cast/C01a-ines-wet/pick.png', wet.tiles);
  ok('a look\'s element is an image element (the person carries the video element)', wet.tiles.find((t) => t.key === 'element')?.label === 'Image el.', wet.tiles);
  ok('a look named in a scene file with no folder is a look still to make', burn.toMake === true && burn.state === 'todo', burn);
  ok('her own video element shows on her row', ines.tiles.find((t) => t.key === 'element')?.label === 'Video el.' && ines.tiles.find((t) => t.key === 'element')?.mark === 'done', ines.tiles);
  ok('her scenes: every scene that names her or a look', ines.scenes.join() === 'S1,S2,S3', ines.scenes);
  ok('every ID of the look finds the person (a card about C01a, the person\'s page)', memberOf(cast, 'C01a')?.id === 'C01' && memberOf(cast, 'C01b')?.id === 'C01' && memberOf(cast, 'C01')?.id === 'C01');

  const silent = cast.groups.silent.members;
  ok('the ferryman in the non-speaking box, his name without "(no lines)"', silent.length === 1 && silent[0].id === 'C02' && silent[0].name === 'The ferryman' && silent[0].kind === 'silent', silent.map((m) => [m.id, m.name, m.kind]));
  ok('a silent one has no voice tile to make', silent[0].tiles.find((t) => t.key === 'voice')?.mark === 'none', silent[0].tiles);

  const objects = cast.groups.object.members;
  ok('two objects', objects.map((o) => o.id).join() === 'P01,P02', objects.map((o) => o.id));
  const [lantern, ferry] = objects;
  ok('the prop shows its pick.png', lantern.avatar === 'props/P01-lantern/pick.png' && lantern.tiles[0].mark === 'done', lantern);
  ok('the prop\'s picture not picked is its earlier one', lantern.earlier?.join() === 'props/P01-lantern/r1/P01-lantern-r1-1.png', lantern.earlier);
  ok('the object\'s inside is the place of the same folder name, with its views', ferry.place?.id === 'L02' && ferry.place.views === 2 && ferry.tiles.some((t) => t.key === 'inside' && t.mark === 'done'), ferry.place);
  ok('the lantern is used in S1 and S2, the ferry in S2', lantern.scenes.join() === 'S1,S2' && ferry.scenes.join() === 'S2', [lantern.scenes, ferry.scenes]);

  console.log(bad ? `\nlooks-film · ${bad} of ${checks} checks failed` : `\nlooks-film · ${checks} checks passed`);
  if (bad) process.exitCode = 1;
}

main().catch((e) => { console.error(e); process.exitCode = 1; }).finally(() => rmSync(root, { recursive: true, force: true }));
