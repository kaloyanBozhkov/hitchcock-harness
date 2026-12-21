// npx tsx scripts/taste-row-test.ts
// taste.md's new row (src/server/actions/taste.ts appendTasteRow, through Writer.insertInto in actions/writes.ts) on a
// temp film repo: the row goes after the last row of "## The record", the rest of the file as it was; a taste.md
// changed between the read and the write is refused with nothing written; a held taste.md.lock refuses too, and no
// lock or temporary file is left behind. The temp folder is deleted after.
import { mkdtempSync, promises, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { appendTasteRow, type TasteRow } from '../src/server/actions/taste';
import { Writer } from '../src/server/actions/writes';

const root = mkdtempSync(path.join(os.tmpdir(), 'taste-row-test-'));
const file = path.join(root, 'taste.md');

let checks = 0;
function check(what: string, ok: boolean, got?: unknown): void {
  checks++;
  if (!ok) { console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got).slice(0, 600)}`}`); throw new Error(`failed: ${what}`); }
  console.log(`ok · ${what}`);
}

const HEAD = '# Taste\n\n## The record\n\n| Date | Film | Choice | Candidates | Pick | What it says | Words | Predicted | Right |\n|---|---|---|---|---|---|---|---|---|\n';
const OLD = '| 2026-12-01 | Film | C01 face | r1 (3) | **r1-2** | – | mine | no prediction made | – | – |\n';
const TAIL = '\n## Score\n\n1 of 1\n';
const ROW: TasteRow = { date: '2026-12-21', film: 'Maren', choice: 'C01 Maren face', candidates: 'r2-faces: r2-1 … r2-15 (15)', pick: 'r2-7', words: 'the stern one' };
const w = (): Writer => new Writer('taste row test', (p) => path.relative(root, p), false, path.join(root, 'writes.log'));
const left = (): string[] => readdirSync(root).filter((n) => n !== 'taste.md' && n !== 'writes.log');

async function refused(what: string, p: Promise<unknown>, said: string): Promise<void> {
  const e = await p.then(() => undefined, (err: unknown) => err as Error);
  check(`${what}: refused, "${said}"`, e?.message === said, e?.message ?? 'not refused');
}

async function main(): Promise<void> {
  writeFileSync(file, HEAD + OLD + TAIL);
  const { line } = await appendTasteRow(root, ROW, w());
  check('the row goes after the record\'s last row, the rest as it was', readFileSync(file, 'utf8') === HEAD + OLD + `${line}\n` + TAIL, readFileSync(file, 'utf8'));
  check('the row is the pick\'s', line.startsWith('| 2026-12-21 | Maren | C01 Maren face |') && line.includes('**r2-7**'), line);

  const before = readFileSync(file, 'utf8');
  const fsp = promises as { readFile: typeof promises.readFile };     // taste.ts and writes.ts read through this object
  const read = fsp.readFile;
  let reads = 0;
  fsp.readFile = (async (...args: Parameters<typeof read>) => {
    if (String(args[0]) === file && ++reads === 2) writeFileSync(file, before.replace('1 of 1', '1 of 2'));   // Alma, meanwhile
    return read(...args);
  }) as typeof read;
  try {
    await refused('taste.md changed between the read and the write', appendTasteRow(root, { ...ROW, pick: 'r2-8' }, w()), 'taste.md changed while the harness was writing to it; nothing written');
  } finally {
    fsp.readFile = read;
  }
  check('nothing written: the other change stays, no second row', readFileSync(file, 'utf8') === before.replace('1 of 1', '1 of 2'));

  writeFileSync(`${file}.lock`, '');
  await refused('taste.md.lock held by another writer', appendTasteRow(root, { ...ROW, pick: 'r2-9' }, w()), 'taste.md is being written by another writer (taste.md.lock); nothing written, try again');
  rmSync(`${file}.lock`);
  check('no lock or temporary file left', left().length === 0, left());
  console.log(`\ntaste-row · ${checks} checks passed`);
}

main().catch((e) => { console.error(e); process.exitCode = 1; }).finally(() => rmSync(root, { recursive: true, force: true }));
