// npm run flow -- --show          which Film Flow folder is live, where that comes from, and whether it has a card
// npm run flow -- --set <folder>  makes <folder> the live one (<HARNESS_DIR>/flow.json); refused without an index note
// Reads the flow folder, never writes in it. A running Alma takes a new folder at her next start (src/server/flow.ts).
import { readdirSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { cardNoteIn, cardText, flowSettingFile, indexNoteOf, liveFlowSync, setFlowSetting, stripFrontMatter, CARD_CAP } from '../src/server/flow';

const FROM = { env: 'HARNESS_FLOW_DIR', setting: 'the setting', default: 'the app\'s default, studio/flow (no setting)' };

function show(): void {
  const { dir, from, version, notePrefix } = liveFlowSync();
  console.log(`live flow folder: ${dir}`);
  console.log(`from: ${FROM[from]}${from === 'setting' ? ` (${flowSettingFile()})` : ''}`);
  console.log(`version: ${version} (its notes: "${notePrefix}…"; the app's pages and Alma's standing text follow it)`);
  let names: string[] = [];
  try { names = readdirSync(dir); } catch (e) { console.log(`not readable: ${(e as Error).message}`); return; }
  console.log(`index note: ${indexNoteOf(dir) ?? 'none'}`);
  const card = cardNoteIn(names);
  if (!card) return console.log('card: none (nothing is added to Alma)');
  const md = readFileSync(path.join(dir, card), 'utf8');
  const c = cardText(md);
  console.log(`card: ${card}, ${stripFrontMatter(md).length} characters${c.cut ? ` (over ${CARD_CAP}: only the first ${CARD_CAP} are given)` : ''}; given to every Alma at start and after each compaction`);
}

const i = process.argv.indexOf('--set');
if (i >= 0) {
  const folder = process.argv[i + 1];
  if (!folder) { console.error('--set needs a folder'); process.exit(2); }
  const r = setFlowSetting(folder);
  if (!r.ok) { console.error(`refused: ${r.why}`); process.exit(1); }
  console.log(`set: ${path.resolve(folder)} (index note ${r.index}) in ${flowSettingFile()}`);
  if (process.env.HARNESS_FLOW_DIR) console.log(`note: HARNESS_FLOW_DIR is set and wins over the setting (${process.env.HARNESS_FLOW_DIR})`);
  console.log('Each Alma takes it at her next start.');
  show();
} else if (process.argv.includes('--show') || process.argv.length <= 2) {
  show();
} else {
  console.error('usage: npm run flow -- --show | --set <folder>');
  process.exit(2);
}
