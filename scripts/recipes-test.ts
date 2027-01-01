// npm run recipes:test
// Alma's recipes say things the code has to agree with: which words in a sub-agent's name light which step of
// the board (recipes/dispatch.md, against aimOf), and which places a card can name (recipes/show.md, against
// FEED_PLACES). This reads the recipes and checks them against the code, so one cannot drift from the other.
import { execFileSync } from 'node:child_process';
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { aimOf } from '../src/components/lib/derive';
import { RECIPES } from '../src/server/recipes';
import { FEED_PLACES, type TaskCard } from '../src/server/types';
import { pageHref } from '../src/components/shell/AlmaText';
import { validateRelease, RELEASE_REL } from '../src/components/release/file';
import { OP_NAMES } from '../src/components/release/ops';
import { SMALL_ENOUGH } from '../src/components/release/outfile';
import { PLATFORM_KINDS } from '../src/components/release/platforms';
import { optionsTag } from '../src/server/edit/render-options';
import { variantBase } from '../src/server/edit/render';
import { almaAppendPrompt } from '../src/server/claude/process';
import { MASTER_SOUND, masterCleanRel, masterRel } from '../src/components/edit/masters';
import { checkDrop, DROP_DIR, DROP_NAME, isDropFile } from '../src/server/edit/alma-drop';
import { QC_SPECS } from '../src/components/lib/qc';
import { SCRIPT_EDITED_KIND, scriptEditedMessage } from '../src/lib/script-edit';
import { BEFORE_EVERY_UPLOAD, beforeEveryUploadIn, RELEASE_STAGE } from '../src/server/films/read/release';
import { flowNoteOf } from '../src/lib/flow-version';
import { indexNoteOf, liveFlowSync, noteInFlow } from '../src/server/flow';
// it only reads Alma's prompt (process.ts); the dry run anyway, so nothing loaded here can start a real claude
process.env.HARNESS_ALMA_DRYRUN = '1';
const ALMA_APPEND_PROMPT = almaAppendPrompt();

const STEP: Record<string, string> = {
  Story: 'story', Locations: 'loc', Views: 'views', Shots: 'shots', Previz: 'previz', Faces: 'faces', Clothing: 'clothing', Sheet: 'sheet', Voices: 'voices',
  Elements: 'elements', Scenes: 'scenes', Edit: 'edit', Finish: 'finish', Sound: 'sound', Release: 'release',
};
let bad = 0;
const fail = (m: string): void => { bad++; console.error(`✗ ${m}`); };
const node = (name: string): string | undefined => aimOf({ title: `Alma › ${name}` } as TaskCard).node;

for (const [k, p] of Object.entries(RECIPES)) if (!existsSync(p)) fail(`recipe "${k}" is missing: ${p}`);

const dispatch = readFileSync(RECIPES.dispatch, 'utf8');
let checked = 0;
for (const line of dispatch.split('\n')) {
  const cells = line.split('|').map((c) => c.trim());
  const want = STEP[cells[1] ?? ''];
  if (!want || cells.length < 5) continue;
  // every word the row promises, as a bare job name, and every example
  const words = cells[2].split(',').map((w) => w.trim()).filter(Boolean).map((w) => `${w} · x`);
  const examples = [...cells[3].matchAll(/`([^`]+)`/g)].map((m) => m[1]);
  for (const name of [...words, ...examples]) {
    checked++;
    const got = node(name);
    if (got !== want) fail(`dispatch.md: "${name}" should light ${want}, lights ${got ?? 'nothing'}`);
  }
}
if (checked < 40) fail(`dispatch.md: only ${checked} names found in the table (the table moved?)`);
for (const [name, want] of [['qc · S4 take 2', 'scenes'], ['QC · C01', 'sheet'], ['qc · L01', 'loc'], ['QC · S3', 'scenes'], ['QC · film', 'edit'], ['voice fix · C02', 'sound'], ['caption cut · v3', 'edit'], ['1080p master · v12', 'finish'], ['master · L01', 'loc']] as const) {
  if (node(name) !== want) fail(`"${name}" should light ${want}, lights ${node(name) ?? 'nothing'}`);
}
const ids = aimOf({ title: 'Alma › pick-up · FIX-S3-grin for C05-C06 at L01' } as TaskCard).ids.join(',');
const two = aimOf({ title: 'Alma › pick-up · FIX-S2S3-gull' } as TaskCard);
if (two.ids.join(',') !== 'S2,S3' || two.node !== 'scenes') fail(`"FIX-S2S3-gull" read as ${two.node} on "${two.ids.join(',')}"`);
if (ids !== 'S3,C05-C06,L01') fail(`ids read as "${ids}"`);

// a library model made by hand: its job name is no film's step, dispatch says one at a time, and the recipe keeps the rules
// that protect the user's open Blender and the gates (its calls are checked against the guard in blender-guard-test)
const job = 'modeler · Grumpy baker · grumpy-baker';
if (node(job)) fail(`"${job}" should light no step, lights ${node(job)}`);
if (!dispatch.includes(`\`modeler · <name> · <id>\` (\`${job}\`)`) || !dispatch.includes('through the recipe `recipes/model.md`. One at a time')) fail('dispatch.md does not send a library model to recipes/model.md, one at a time');
const model = readFileSync(RECIPES.model, 'utf8');
for (const line of ['`modeler · <name> · <id>`', `\`${job}\``, '**One user of the open Blender at a time.**', '- `unsaved`: stop. Send nothing more to Blender', '**Never save the user\'s file.**',
  '**A new built file each time, never one written over.**', '**Every path is written out in full, as one piece of text**', '**Nothing is rendered from the open Blender.**',
  '**A gate that fails is fixed in the built file, never waived.**', 'After three tries on the same gate, stop and report its numbers.', '**You report to Alma and never ask the user.**',
  'Hand-in refuses without it.', '`{"kind": "built", "by": "modeler", "base": null}`', 'A prop, or a character with no mouth, cannot be published yet'])
  if (!model.includes(line)) fail(`model.md does not say: ${line}`);
// the two other starts (#115): money waits for the press on the page, the user's file is copied, and no gate is eased for them
for (const line of ['**A yes in the thread is not the go**', 'you never write an answer on the card', "The user's file is only ever read. What is worked on is a copy.", 'No gate is eased for them', 'you never quote, and never run a paid job',
  'generate.py quote <bench> --cid C01 --prompt', 'model.py base <id> --from "<the file>"', '### A generated start (Alma)', '### A start from a file (Alma)', '### From a received body'])
  if (!model.includes(line)) fail(`model.md does not say: ${line}`);
// …the app's words for a new model name those sections
const asksFor = readFileSync(path.resolve('src', 'server', 'workshop', 'actions.ts'), 'utf8');
for (const name of ['A generated start', 'A start from a file']) if (!asksFor.includes(`"${name}"`) || !model.includes(`### ${name}`)) fail(`the app's message to Alma and model.md do not both have "${name}"`);
// the heights it names are the ones the build guide warns outside of (measured, build_heights.json)
type Heights = Record<'default' | 'least' | 'most', number>;
const { boxes, rounded, received } = JSON.parse(readFileSync(path.resolve('studio', 'tools', 'blender', 'build_heights.json'), 'utf8')) as Record<'boxes' | 'rounded', Heights> & { received: Record<'boxes' | 'rounded', Heights> };
for (const line of [`a blocky character is ${boxes.default.toFixed(1)} m tall and a cute one ${rounded.default.toFixed(1)} m`,
  `A blocky one passes the gates from ${boxes.least} to ${boxes.most} m, a cute one from ${rounded.least} to ${rounded.most} m`,
  `pass from ${received.boxes.least} to ${received.boxes.most} m (blocky) and from ${received.rounded.least} to ${received.rounded.most} m (cute)`])
  if (!model.includes(line)) fail(`model.md does not say: ${line}`);

// The studio's tools as a recipe names them: every one is there and takes the command and the flags it is given, and every guide and
// template it points to is there. A tool that is missing has no
// command or flag to look at. Returns how much was looked at.
const TOOLS = path.resolve('studio', 'tools');
const PY = (readdirSync(TOOLS, { recursive: true }) as string[]).filter((f) => f.endsWith('.py'));
const source = (f: string): string => readFileSync(path.join(TOOLS, f), 'utf8');
const KIT = PY.filter((f) => f.startsWith('previz/kit/')).map(source).join('\n');
function checkTools(name: string, recipe: string): { tools: number; flags: number } {
  const code = [...recipe.replace(/```(python|json|markdown)[\s\S]*?```/g, '').matchAll(/```sh\n([\s\S]*?)```|`([^`\n]+)`/g)].map((m) => m[1] ?? m[2]);
  // a tool is named by its path from the studio folder or by its name alone; the film's own voices/spec.py is no tool
  const found = new Map<string, string>();
  const gone = new Set<string>();
  for (const [named] of code.join('\n').matchAll(/[\w/-]*\w\.py\b/g)) {
    const base = path.basename(named);
    if (base === 'spec.py') continue;
    const file = PY.find((f) => `tools/${f}` === named) ?? (named === base ? PY.find((f) => path.basename(f) === base) : undefined);
    if (file) found.set(named, source(file)); else { gone.add(named); fail(`${name} names ${named}, which is not in studio/tools`); }
  }
  let flags = 0;
  for (const c of code) {
    if ([...gone].some((named) => c.includes(named))) continue;
    const here = [...found].filter(([named]) => c.includes(named));
    for (const [named, text] of here) {
      const command = c.split(named)[1].match(/^ ([a-z]+)\b/)?.[1];
      if (command && !text.includes(`'${command}'`)) fail(`${name}: ${named} has no command ${command}`);
    }
    // a scene script takes the kit's flags, and a flag written alone is one of a tool the recipe names
    const text = [...(here.length ? here : [...found]).map(([, t]) => t), ...(!here.length || c.includes('blender_run.py') ? [KIT] : [])].join('\n');
    for (const [flag] of c.matchAll(/--[a-z][a-z-]+/g)) {
      flags++;
      if (!text.includes(flag)) fail(`${name}: nothing takes ${flag} in "${c.slice(0, 80)}"`);
    }
  }
  for (const [doc] of recipe.matchAll(/\b(?:tools\/[\w/-]+|templates\/[\w/-]+)\.md\b/g)) if (!existsSync(path.resolve('studio', doc))) fail(`${name} points to ${doc}, which is not there`);
  return { tools: found.size, flags };
}

// a Blender film's recipe (#28): its tools, and its scene script calls what the kit has
{
  const recipe = readFileSync(RECIPES.blender, 'utf8');
  const script = /```python\n([\s\S]*?)```/.exec(recipe)?.[1] ?? '';
  const { tools, flags } = checkTools('blender-film.md', recipe);
  // the judge of a landed take: the guide points to the QC recipe's part, and does not say its commands again
  if (!recipe.includes('`recipes/qc-critic.md`, "A Blender take"') || !readFileSync(RECIPES.qc, 'utf8').includes('\n## A Blender take\n') || !existsSync(path.resolve('studio', 'take-faults.md'))) fail('blender-film.md does not send a landed take to the judge of qc-critic.md');
  if (tools < 10 || flags < 30) fail(`blender-film.md: only ${tools} tools and ${flags} flags found (its commands moved?)`);
  for (const [, fn] of script.matchAll(/(?<![\w.])([a-z_]+)\(/g)) {
    if (fn !== 'dict' && !new RegExp(`^def ${fn}\\(`, 'm').test(KIT)) fail(`blender-film.md's scene script calls ${fn}(), which the kit does not have`);
  }
}

const show = readFileSync(RECIPES.show, 'utf8');
const atLine = show.split('\n').find((l) => l.startsWith('- `"at"`')) ?? '';
const said = [...atLine.split('One of')[1]?.split('. ')[0]?.matchAll(/`([a-z]+)`/g) ?? []].map((m) => m[1]);
if (said.join(',') !== FEED_PLACES.join(',')) fail(`show.md lists the places as [${said.join(', ')}], the reader takes [${FEED_PLACES.join(', ')}]`);

// the release recipe: its example is a file the harness accepts, its kinds are the module's, its file is the
// one the page writes, dispatch names the file's writers, and a platform's own page is a place a link can name
const rel = readFileSync(RECIPES.release, 'utf8');
const example = /```json\n([\s\S]*?)\n```/.exec(rel)?.[1];
try { const v = validateRelease(JSON.parse(example ?? '')); if (v.problems.length) fail(`release.md: the example does not check out: ${v.problems.join(' ')}`); } catch (e) { fail(`release.md: the example is not JSON (${(e as Error).message})`); }
const kindsLine = rel.split('\n').find((l) => l.includes('`kind`: one of')) ?? '';
const kinds = [...kindsLine.split('one of')[1]?.split('(')[0]?.matchAll(/`([a-z-]+)`/g) ?? []].map((m) => m[1]);
if (kinds.join(',') !== PLATFORM_KINDS.join(',')) fail(`release.md lists the kinds as [${kinds.join(', ')}], the module has [${PLATFORM_KINDS.join(', ')}]`);
if (!rel.includes(RELEASE_REL)) fail(`release.md does not name ${RELEASE_REL}`);
if (!dispatch.includes(`\`${RELEASE_REL}\``)) fail(`dispatch.md's "Who writes what" does not name ${RELEASE_REL}`);
for (const op of ['ask', 'go', 'answer']) if (!OP_NAMES.includes(op as never)) fail(`the page has no "${op}" operation`);
if (pageHref('f', 'page:release/tiktok')?.href !== '/films/f/release/tiktok') fail(`page:release/tiktok leads to ${pageHref('f', 'page:release/tiktok')?.href}`);
if (!/page:release\/tiktok/.test(show)) fail('show.md does not say how to link a platform\'s page');

// the edit recipe: Alma changes the cut only with a drop, reads its
// answer, never writes the working cut, a version or the history; the old "every change is a new version" is gone
const edit = readFileSync(RECIPES.edit, 'utf8');
const EDIT_SAYS = [
  // a take's cuts checked against its plan (server/edit/cutChoose.ts): the mark, the note, cuts.json winning
  'the take shows an amber "7 shots found, 8 planned" in the Takes view and on New takes',
  'A take with `cuts.json` is never checked or marked.',
  // a variation of a take: the folder's variation.json, and never put in the film by her
  '`{"from": "<the source take\'s file, exactly as the chip gave it>", "note": "<the user\'s words>", "startedAt": "<ISO time>"}`',
  '**A variation is never put in the film by you.**',
  // only some shots of the take changed: the shots, named as the Takes view names them
  '- **When only some shots change**, add `"shots"` to that `variation.json`',
  'for example `"shots": ["3"]` or `"shots": ["3", "4a"]`',
  // and the view leaves the unchanged shots out of the row
  'The view then shows only those shots in the variation\'s row, each under its own shot, and leaves the others out',
  'You change it with one drop file per piece of work: the harness checks it, takes it in as one step the user can undo, and saves it as a version with your note.',
  '**You change the cut only with a drop.** Read `cut/working.json`, keep its `rev`, and write your change as one new file, `cut/alma/<YYYYMMDD-HHMMSS>.json`, with a one-line note. One drop per piece of work.',
  'Never write `cut/working.json`, a version `cut/v<n>.json`, the history (`harness/cut-history.json`, `harness/cut-states/`) or an answer file, yours or anyone\'s, and never delete a file in `cut/`.',
  '**Every cut change goes through a drop first, the terminal way included.**',
  '1. **Read `assets/films/<film>/cut/working.json`** right before you start, and keep its `rev`.',
  '3. **Write the drop**, `cut/alma/<YYYYMMDD-HHMMSS>.json`',
  'Write the file to a temp name in the same folder, then rename it, so the harness never reads half a file.',
  'mv -n "cut/alma/$stamp.json.tmp" "cut/alma/$stamp.json"',
  '4. **Read the answer**, `cut/alma/<the same name>.answer.json`, a few seconds later. `{"taken": true, "rev": 15, "version": "v241"}`',
  '5. **If it is refused**, the answer says `"taken": false` and `why` says why in plain words. Nothing was written to the cut.',
  '`since` lists the words of the steps made since: read `cut/working.json` again, make your change on it and write a new drop.',
  'Never change or rewrite a drop or an answer; every try is a new drop with a new name.',
  '**To render the cut as it is now**, it must be a saved version. When you changed the cut, write the drop first: a taken drop names its version in the answer, and that is the version to render.',
  'ask the user to save (Save on the Edit page). Never save the user\'s edits for them.',
  'They become a version only when the user saves.',
  'and every change is a step (Command-Z undoes it).',
  '**Back to v3**: the user does this on the Edit page',
  '- **One drop per piece of work**, with its note in one line,',
];
for (const line of EDIT_SAYS) if (!edit.includes(line)) fail(`edit.md does not say: ${line.slice(0, 90)}`);
// the timeline from day one: the one cut route Alma posts to, its three actions as the route takes them,
// and the line in dispatch.md that says when
for (const line of ['**You never write a planned clip**', "-d '{\"action\":\"update\"}'", '{"action":"take","scene":"S3","take":"take 1"}', '{"action":"boards","scene":"S3"}', '{"action":"layout","scene":"S3","previz":2}', '**"Update the timeline" leaves a scene with `layout` clips as it is**', 'except `cut/plan`, below.', 'It renders once every scene\'s take is in.']) {
  if (!edit.includes(line)) fail(`edit.md does not say: ${line}`);
}
if (!dispatch.includes('**The timeline follows the work.** After the script lock, after the shot lists and after each scene\'s boards, bring the timeline up to date')) fail('dispatch.md does not say when to bring the timeline up to date');
const EDIT_GONE = ['every change is a new file', 'Never edit a version in place', 'Every cut change goes through a version first', 'Find the current version', 'Undo to v3', 'One change per version', 'every change is a version', 'are saved as one version once the user stops pressing', 'into the cut as the next version', 'write it as the next version', 'Fix it in the next version'];
for (const old of EDIT_GONE) if (edit.includes(old)) fail(`edit.md still says the old way: "${old}"`);
// the cleaned dialogue: a cleaned voice goes under the dialogue on a track
// of its own, only on the user's word and only the stretch asked; the original is muted, never repointed
for (const line of ['## A cleaned or separated voice ', 'Never make such a track by yourself, and never repoint the original: its clip keeps its `src`.', '"cleanedFrom": "A1"', 'split the shot at the stretch\'s edges first, the picture and its dialogue clip both', '`"notCleaned": "take changed"`', 'stays exactly as it is. Do not convert it unless the user asks.', 'on a clip (`"muted": true`) it drops that clip from everything that plays or mixes']) {
  if (!edit.includes(line)) fail(`edit.md does not say: ${line}`);
}
if (edit.includes('a colour pass, a cleaned or separated voice, a mix')) fail('edit.md still repoints a cleaned voice\'s clip at the new file');
const sh = /```sh\n([\s\S]*?)\n\s*```/.exec(edit)?.[1] ?? '';
if (!sh.includes(`mkdir -p ${DROP_DIR}`) || !/date -u \+%Y%m%d-%H%M%S/.test(sh)) fail('edit.md: the drop\'s shell lines do not make the folder and the name the watcher takes');
const stamp = '20261114-101500';
if (!DROP_NAME.test(`${stamp}.json`) || !DROP_NAME.test(`${stamp}-2.json`) || isDropFile(`${stamp}.json.tmp`) || isDropFile(`${stamp}.answer.json`)) fail('the drop names the recipe gives are not the ones the watcher takes');
const dropExample = { basedOnRev: 14, note: 'S7 head trimmed 12 frames at 00:01:56:01, ripple', tracks: [{ id: 'V1', kind: 'video', clips: [] }], markers: [] };
if (checkDrop(dropExample).problems.length) fail(`a drop as the recipe writes it is refused: ${checkDrop(dropExample).problems.join('; ')}`);
for (const k of ['basedOnRev', 'note', 'tracks', 'markers']) if (!edit.includes(`"${k}"`)) fail(`edit.md does not name the drop's field "${k}"`);
const almaLine = ALMA_APPEND_PROMPT.split('\n').find((l) => l.startsWith('Edits of the cut')) ?? '';
for (const bit of ['read cut/working.json, keep its rev, and write one drop, cut/alma/<YYYYMMDD-HHMMSS>.json, per piece of work, then read its answer beside it', 'Never write cut/working.json, a cut/v<n>.json or the history yourself', 'is written as a drop before it is rendered', RECIPES.edit]) {
  if (!almaLine.includes(bit)) fail(`ALMA_APPEND_PROMPT's edit line does not say: ${bit.slice(0, 80)}`);
}
if (/a new cut\/v<n>\.json per change|as the next cut\/v<n>\.json/.test(ALMA_APPEND_PROMPT)) fail('ALMA_APPEND_PROMPT still tells Alma to write versions');

// the smaller file: the file names edit.md gives are the ones the render writes, and both recipes say how it
// is asked for and that the final stays the user's to name
for (const o of [{ loudness: { lufs: -14, truePeak: -1 }, small: true as const }, { small: true as const }]) {
  const name = `${variantBase('v230', 'master', optionsTag(o)).split('/').pop()}.mp4`;
  if (!edit.includes(`\`${name}\``)) fail(`edit.md does not name the smaller file as the render writes it: ${name}`);
}
if (!/- `small: true`/.test(edit) || !/"Smaller file"/.test(edit)) fail('edit.md does not list the option small, or how the user asks for it ("Smaller file")');
if (!/you never write `final\.path`, a smaller final included/.test(rel)) fail('release.md does not say the smaller final is named by the user, never written by Alma');
// which file goes out: the recipe's size is the code's, and Alma never writes the choice herself
if (!rel.includes(`${Math.round(SMALL_ENOUGH / 1e6)} MB or less`)) fail(`release.md does not say a final of ${Math.round(SMALL_ENOUGH / 1e6)} MB or less goes out as it is (outfile.ts SMALL_ENOUGH)`);
if (!/never write `final\.posts`/.test(rel)) fail('release.md does not say Alma never writes final.posts');
if (!OP_NAMES.includes('setPosts') || !/"Post the final \/ Post the smaller file"/.test(rel)) fail('release.md does not name the Release page\'s "Post the final / Post the smaller file", or ops.ts has no setPosts');

// the sharing set: the names edit.md gives are the ones the render writes, the loudness it
// says is the one the master is brought to, and release.md says the master's copy is the final's clean
for (const n of [1, 2]) {
  const [main, clean] = [masterRel('v<n>', n), masterCleanRel('v<n>', n)].map((p) => p.replace(/^cut\/renders\//, ''));
  if (!edit.includes(main) || !edit.includes(clean)) fail(`edit.md does not name the master's files as the render writes them: ${main}, ${clean}`);
}
if (!edit.includes(`${MASTER_SOUND.lufs} LUFS integrated with its true peak under ${MASTER_SOUND.truePeak} dBTP`.replace(/-/g, '−'))) fail('edit.md does not give the master\'s loudness as the render makes it');
if (!/that master's `v<n>-master\.no-subtitles\.mp4`, made in the same run, with no `options`/.test(rel)) fail('release.md does not say the master\'s copy without subtitles is the final\'s clean');

// The live Film Flow (src/server/flow.ts liveFlow: HARNESS_FLOW_DIR, the setting, else studio/flow, its version from its
// index note): the app and the recipes name its notes without a version ("the flow note 7 Takes", QC_SPECS' "7 Takes"), so a
// new version changes no code. Every note the QC chips, the QC recipe and the release page name is a note of the live folder,
// none of the recipes or Alma's prompt names a versioned note ("Flow v3.5 - …", "Film Flow v3.5") or still speaks of the
// old way (the review page and its build and tunnel, DaVinci Resolve, the long-take cut route before v3.2, that is
// `build_cut.py` and `cut/longtake-v<k>.json`, a finished film apart from the app's master, answers "by ID"). The words
// "long take" are not banned: from Film Flow v3.5 a long
// take is a normal way to make an action scene and a recipe may name one; only the old route's script and file name
// are. Each note named is in the rules folder and the Release note's "Before every upload" still reads.
const live = liveFlowSync();
const FLOW_DIR = live.dir;
const note = (name: string): string => flowNoteOf(live.version, name);
const RELEASE_NOTE = note(RELEASE_STAGE);
const qcRecipe = readFileSync(RECIPES.qc, 'utf8');
const recipeNotes = [...qcRecipe.matchAll(/^\| `[a-z]+` \|.*\| ([0-9]+[a-z]? [A-Z][^|(]*?)\s*(?:\([^|]*\))?\s*\|$/gm)].map((m) => m[1].trim());
if (recipeNotes.length < 12) fail(`qc-critic.md: only ${recipeNotes.length} stage notes found in its table`);
for (const q of QC_SPECS) if (!recipeNotes.includes(q.note)) fail(`qc-critic.md does not name ${q.note} (the ${q.stage} chip's note)`);
for (const nm of [...QC_SPECS.map((q) => q.note), ...recipeNotes]) if (/Flow v\d/.test(nm)) fail(`a note named with its version: "${nm}"`);
if (indexNoteOf(FLOW_DIR) !== `Film Flow v${live.version}.md`) fail(`the live version ${live.version} is not the rules folder's index note (${FLOW_DIR}: ${indexNoteOf(FLOW_DIR)})`);
if (live.notePrefix !== `Flow v${live.version} - `) fail(`the note prefix is not v${live.version}'s: ${live.notePrefix}`);
if (!process.env.HARNESS_FLOW_DIR && !/\/studio\/flow$/.test(FLOW_DIR) && live.from === 'default') fail(`the rules folder is not studio/flow: ${FLOW_DIR}`);
const OLD_WAY = ['build.py', 'review page', 'tunnel', 'final-clean', 'Resolve', 'build_cut.py', 'longtake', 'by ID', 'Flow v3.1', 'Film Flow v3.1', 'Flow v3.2 - ', 'Flow v3.3 - ', 'Film Flow v3.3'];
for (const [k, p] of Object.entries(RECIPES)) {
  const text = readFileSync(p, 'utf8');
  for (const w of OLD_WAY) if (text.includes(w)) fail(`recipes/${path.basename(p)} (${k}) still says "${w}"`);
  if (k !== 'release' && text.includes('kit.md')) fail(`recipes/${path.basename(p)} still names kit.md`);
}
for (const w of OLD_WAY) if (ALMA_APPEND_PROMPT.includes(w)) fail(`ALMA_APPEND_PROMPT still says "${w}"`);
// no versioned note name anywhere Alma reads: the recipes and her standing text name notes without the version
for (const [k, p] of Object.entries(RECIPES)) { const m = /(?:Film )?Flow v\d[\d.]*/.exec(readFileSync(p, 'utf8')); if (m) fail(`recipes/${path.basename(p)} (${k}) names a version: "${m[0]}"`); }
{ const m = /(?:Film )?Flow v\d[\d.]*/.exec(ALMA_APPEND_PROMPT); if (m) fail(`ALMA_APPEND_PROMPT names a version: "${m[0]}"`); }
// and no spend rule of its own (the flow's card and standing rules hold them all)
for (const w of ['Go for the video?', 'take precedence', '5 credits a still', 'one hard gate']) if (ALMA_APPEND_PROMPT.includes(w)) fail(`ALMA_APPEND_PROMPT still carries a spend rule: "${w}"`);
const v32Step16 = '15. Write all copy to these rules:\n    - Bring the evidence.\n16. Before every upload, on each platform (what each platform sets):\n    - Upload the smaller encode.\n    - Turn the AI label on.\n17. **TikTok**\n    - not this';
const v31Step16 = '16. Write the **Before every upload** checklist:\n    - Upload the FINAL.\n17. **TikTok**';
if (beforeEveryUploadIn(v32Step16).join('|') !== 'Upload the smaller encode.|Turn the AI label on.') fail(`"Before every upload" as v3.2 writes it reads as ${JSON.stringify(beforeEveryUploadIn(v32Step16))}`);
if (beforeEveryUploadIn(v31Step16).join('|') !== 'Upload the FINAL.') fail('"Before every upload" as v3.1 wrote it no longer reads');
const rulesRead = (file: string): string | undefined => { try { return execFileSync('/bin/cat', [file], { timeout: 8000, encoding: 'utf8' }); } catch { return undefined; } };
let ruleNotes = 0;
const releaseMd = rulesRead(noteInFlow(FLOW_DIR, RELEASE_STAGE));
if (releaseMd === undefined) fail(`the rules folder has no release note (${FLOW_DIR})`);
else {
  if (!indexNoteOf(FLOW_DIR)) fail(`the live folder has no index note: ${FLOW_DIR}`);
  for (const nm of new Set([...QC_SPECS.map((q) => q.note), ...recipeNotes, '0 Standing rules', '6b Acting', '6c Fight scene'])) {
    if (rulesRead(noteInFlow(FLOW_DIR, nm)) === undefined) fail(`the rules folder has no note "${note(nm)}" in ${FLOW_DIR}`); else ruleNotes++;
  }
  if (!releaseMd.split('\n').some((l) => BEFORE_EVERY_UPLOAD.test(l))) fail(`${RELEASE_NOTE}: no step opens "Before every upload" any more`);
  else if (beforeEveryUploadIn(releaseMd).length < 3) fail(`${RELEASE_NOTE}: "Before every upload" reads as only ${beforeEveryUploadIn(releaseMd).length} items`);
  else if (!/^Upload the smaller encode of the FINAL captioned file natively everywhere\..*no loudness render is made for posting/.test(beforeEveryUploadIn(releaseMd)[0] ?? '')) fail(`${RELEASE_NOTE}: "Before every upload" no longer opens with the smaller encode at the final's own sound: ${JSON.stringify(beforeEveryUploadIn(releaseMd)[0])}`);
  if (/request the loudness master|v<n>-master-lufs14-tp1/.test(releaseMd)) fail(`${RELEASE_NOTE}: still asks for a separate loudness master`);
  const five = rulesRead(noteInFlow(FLOW_DIR, '5 Previz and storyboards')) ?? '';
  if (!/Size, Placement, Angle, Lens, Mount, Focus/.test(five)) fail(`${note('5 Previz and storyboards')} no longer has the shot block qc-critic.md names (Size, Placement, Angle, Lens, Mount, Focus)`);
}

// the Story page's script save: the message kind the harness sends is the one the story recipe explains
{
  const story = readFileSync(RECIPES.story, 'utf8');
  const sent = scriptEditedMessage({ from: 'v1', version: 'v2', changes: [{ scene: 'S2', index: 6, kind: 'line', old: 'a', new: 'b', status: 'applies', label: 'S2 line 4' }] }, 'assets/films/x/script.md');
  if (!sent.includes(`<harness-action kind="${SCRIPT_EDITED_KIND}"`)) fail('the script save does not send its harness-action kind');
  if (!story.includes(`kind="${SCRIPT_EDITED_KIND}"`)) fail(`story.md does not explain kind="${SCRIPT_EDITED_KIND}"`);
  if (!story.includes('the flow note `1 Setup and story`')) fail('story.md does not point to the stage 1 note for the script\'s rules');
  if (!sent.includes('recipes/story.md')) fail('the script save\'s message does not name recipes/story.md');
  for (const bit of ['## Earlier drafts', 'the user\'s edit on the Story page', 'Re-time']) if (!story.includes(bit)) fail(`story.md does not say "${bit}"`);
}
// the asks recipe: the row in ASKS.md, for whoever maintains the copy
{
  const asks = readFileSync(RECIPES.asks, 'utf8');
  if (!asks.includes('ASKS.md')) fail('harness-asks.md does not name ASKS.md');
  if (/design thread/i.test(asks)) fail('harness-asks.md names a design thread');
}

// every section of a recipe that the flow's notes and the chest name ("The cut check" in the app's edit recipe, the
// app's show recipe, "Experiments") is in that recipe, word for word
{
  const named: [string, string][] = [];
  const pages = [FLOW_DIR, path.join(path.dirname(RECIPES.edit), '..', 'chest')].flatMap((d) => { try { return readdirSync(d, { recursive: true }).map(String).filter((n) => n.endsWith('.md')).map((n) => path.join(d, n)); } catch { return []; } });
  for (const f of pages) {
    const t = readFileSync(f, 'utf8');
    for (const m of t.matchAll(/"([^"\n]{4,90})" (?:in|of) the (?:app's )?(edit|show|release|dispatch|story) recipe/g)) named.push([m[2], m[1]]);
    for (const m of t.matchAll(/the app's (edit|show|release|dispatch|story) recipe, "([^"\n]{4,90})"/g)) named.push([m[1], m[2]]);
  }
  for (const [r, sec] of named) if (!readFileSync(RECIPES[r as keyof typeof RECIPES], 'utf8').includes(sec)) fail(`the flow names "${sec}" in the ${r} recipe, which has no such section`);
  if (named.length < 20) fail(`only ${named.length} recipe sections named by the flow's notes (the notes moved?)`);
}

// the judge's faults are in the files the recipe names; whether each entry is whole is judge_report.py's (blender-judge-report-test)
for (const n of ['take-faults.md', 'take-faults-mine.md', 'take-faults-owner.md']) if (!qcRecipe.includes(`\`${n}\``) || (n !== 'take-faults-mine.md' && !existsSync(path.resolve('studio', n)))) fail(`qc-critic.md does not name ${n}, or it is not in studio/`);
// …and nobody's own words are in the one that git tracks
if (/^## /m.test(readFileSync(path.resolve('studio', 'take-faults-owner.md'), 'utf8'))) fail('studio/take-faults-owner.md has entries: it ships empty, a user\'s own belong in take-faults-mine.md, which git ignores');

// from a talk to a film (recipes/talk.md): read by whoever directs from the chat, so it is none of Alma's RECIPES. What it names is there;
// a recipe it sends to has the part it names; and its plan keeps its own rule.
{
  const name = 'talk.md';
  const talk = readFileSync(path.join(path.dirname(RECIPES.blender), name), 'utf8');
  const { tools, flags } = checkTools(name, talk);
  if (tools < 4 || flags < 8) fail(`${name}: only ${tools} tools and ${flags} flags found`);
  for (const [, r, part] of talk.matchAll(/`recipes\/([\w-]+\.md)`(?:, from "([^"\n]+)")?/g)) {
    const file = path.join(path.dirname(RECIPES.blender), r);
    if (!existsSync(file)) fail(`${name} sends to recipes/${r}, which is not there`);
    else if (part && !readFileSync(file, 'utf8').includes(`\n## ${part}\n`)) fail(`${name} names "${part}" in recipes/${r}, which has no such section`);
  }
  const shots = [...talk.matchAll(/^\| S\d+ · \d+ \| ([\d.]+)-([\d.]+) \| (cut|zoom): /gm)].map((m) => [Number(m[1]), Number(m[2])]);
  if (shots.length < 5 || shots.some(([from, to], i) => to - from > 3 || to <= from || from !== (shots[i - 1]?.[1] ?? 0))) fail(`${name}: a shot of its plan is longer than 3 s, or does not start where the one before ends`);
}

// whose characters and style a film starts from: both recipes ask the studio which universe it is in, and one more puts a new film there
for (const [name, command] of [['talk.md', /universe\.py show/], ['talk.md', /new_film\.py [^\n`]*--project/], ['blender-film.md', /universe\.py show --film/], ['model.md', /universe\.py set <universe> --in <id>/]] as const)
  if (!command.test(readFileSync(path.join(path.dirname(RECIPES.blender), name), 'utf8'))) fail(`${name} does not say ${command.source}`);

// a reel's attention review (recipes/reel-critic.md): the recipes send to it where it is due, its jobs' names light the step they are about,
// what it points to is there, and its brief keeps every check with its numbers
{
  const reel = readFileSync(RECIPES.reel, 'utf8');
  const beside = (name: string): string => path.join(path.dirname(RECIPES.reel), name);
  checkTools('reel-critic.md', reel);
  for (const [name, times] of [['story.md', 1], ['blender-film.md', 2], ['talk.md', 1]] as const)
    if (readFileSync(beside(name), 'utf8').split('`recipes/reel-critic.md`').length - 1 < times) fail(`${name} does not send to recipes/reel-critic.md ${times === 1 ? 'once' : 'twice'}`);
  for (const [name, step] of [['script attention · round 1', 'story'], ['cut attention · round 2', 'edit']] as const)
    if (!reel.includes(`\`${name}\``) || node(name) !== step) fail(`reel-critic.md: "${name}" is not named, or lights ${node(name) ?? 'nothing'}`);
  for (const [, r, part] of reel.matchAll(/`recipes\/([\w-]+\.md)`(?:, "([^"\n]+)")?/g))
    if (!existsSync(beside(r)) || (part && !readFileSync(beside(r), 'utf8').includes(`**${part}`))) fail(`reel-critic.md sends to recipes/${r}${part ? `, "${part}"` : ''}, which is not there`);
  const brief = reel.split('\n').filter((l) => l.startsWith('>')).join('\n');
  for (const line of ['**1. The hook (the first 3 seconds).**', '**first frame**', '**sound off**', 'Under 8 you offer **3 to 5 other openings**', '**No shot longer than 3.0 seconds.**', 'Time every line.', 'Always give the **full shot list**',
    '**3. The middle.**', '**4. The ending.**', '**Loop:**', '**5. Words.**', '💀 **Terrible:**', '👎 **Bad:**', '💡 **Suggestion:**', '**the fix, ready to use**', 'Never promise views, never invent numbers.',
    'needs a source you opened in this review', 'no 💀 and no 👎 left and a hook of 8 or more', '`review/attention-<stage>-r<n>.md`'])
    if (!brief.includes(line)) fail(`reel-critic.md's brief does not say: ${line}`);
  for (const line of ['Three rounds for the whole film', '**before the user is asked for their yes to it**', '(16:9) is reviewed only then', "**Never the meaning of the user's words, and not their wording either.**", '**The flow wins.**'])
    if (!reel.includes(line)) fail(`reel-critic.md does not say: ${line}`);
}

// what a Blender film takes from the shelf (#273): the recipes send whoever plans to it first, story.md too; and each `Moments:` line they
// show names moments that are there, with a reason for what is new. (precheck.py reads such a line: test_precheck.py)
{
  const there = new Set(readdirSync(path.resolve('studio', 'moments')));
  for (const [name, lines] of [['talk.md', 1], ['blender-film.md', 1], ['story.md', 0]] as const) {
    const text = readFileSync(path.join(path.dirname(RECIPES.blender), name), 'utf8');
    if (!/tools\/blender\/moment\.py find\b/.test(text)) fail(`${name} does not send to the shelf (tools/blender/moment.py find)`);
    const shown = [...text.matchAll(/^`?Moments: (?!none)(.+?)`?$/gm)].map((m) => m[1]);
    if (shown.length < lines) fail(`${name} shows no "Moments:" line`);
    for (const line of shown) {
      const [taken, made] = line.split('; new: ');
      for (const id of taken.replace(/\([^)]*\)/g, '').split(',').map((x) => x.trim())) if (!there.has(id)) fail(`${name}'s "Moments:" line names ${id}, which is not in studio/moments`);
      if (!/, as \w/.test(made ?? '')) fail(`${name}'s "Moments:" line does not say why the new one is new`);
    }
  }
}

console.log(bad ? `${bad} problem(s)` : `ok · ${checked} job names and ${said.length} places agree with the code; the release recipe's example, ${kinds.length} platform kinds and the platform page link too; the edit recipe's ${EDIT_SAYS.length} drop sentences and the edit line of Alma's prompt; the smaller file's names; ${QC_SPECS.length} QC notes and the release note are named without a version, the live flow is v${live.version} (${path.basename(FLOW_DIR)}, from ${live.from})${ruleNotes ? ` (${ruleNotes} found in the rules folder, \"Before every upload\" reads)` : ''}, no recipe speaks of the old way`);
process.exit(bad ? 1 : 0);

