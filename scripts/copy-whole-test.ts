// npx tsx scripts/copy-whole-test.ts
// Writer.copyNew puts a file in place only once it is complete (src/server/actions/writes.ts copyWhole): a render's
// master copied into cut/renders/ while the server is stopped must never sit there half written under its real name.
// In a temp folder (deleted after): the copy has the same bytes; the target never exists before the copy is whole (a
// watcher polls the folder while a 200 MB copy runs); no temporary file is left; an existing target is refused with
// EEXIST and left as it was; a leftover temporary name of a copy that was cut does not block the next copy; a copy
// from a missing file leaves nothing.
import { createHash } from 'node:crypto';
import { closeSync, existsSync, mkdtempSync, openSync, readdirSync, readFileSync, rmSync, statSync, writeFileSync, writeSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';

let checks = 0;
function check(what: string, ok: boolean, got = ''): void {
  checks++;
  console.log(`${ok ? 'ok' : 'FAIL'} · ${what}${got ? ` · ${got}` : ''}`);
  if (!ok) throw new Error(`failed: ${what}`);
}
const root = mkdtempSync(path.join(os.tmpdir(), 'copy-whole-test-'));
const md5 = (f: string) => createHash('md5').update(readFileSync(f)).digest('hex');

async function main(): Promise<void> {
  process.env.HARNESS_DIR = path.join(root, 'harness');
  const { Writer, partialName } = await import('../src/server/actions/writes');
  const w = new Writer('copy-whole-test', (p) => p);
  const src = path.join(root, 'src.bin');
  const fd = openSync(src, 'w');
  const chunk = Buffer.alloc(8 * 1024 * 1024, 7);
  for (let i = 0; i < 25; i++) { chunk[0] = i; writeSync(fd, chunk); }
  closeSync(fd);
  const out = path.join(root, 'renders', 'v1-master.mp4');

  console.log('== a 200 MB copy, watched while it runs');
  const size = statSync(src).size;
  let seenPartial = 0;
  let polls = 0;
  const timer = setInterval(() => {
    polls++;
    try { if (statSync(out).size !== size) seenPartial++; } catch { /* not there yet */ }
  }, 1);
  await w.copyNew(src, out, 'test');
  clearInterval(timer);
  check('the target was never seen with a part of the file', seenPartial === 0, `${polls} looks`);
  check('the copy has the same bytes', md5(out) === md5(src));
  check('no temporary file is left beside it', readdirSync(path.dirname(out)).join(',') === 'v1-master.mp4', readdirSync(path.dirname(out)).join(','));
  check('the write is logged once', w.records.length === 2 && w.records[1].op === 'copy');

  console.log('== an existing target');
  writeFileSync(path.join(root, 'small.txt'), 'new');
  let code = '';
  try { await w.copyNew(path.join(root, 'small.txt'), out); } catch (e) { code = (e as NodeJS.ErrnoException).code ?? ''; }
  check('refused with EEXIST', code === 'EEXIST', code);
  check('the file there is unchanged', md5(out) === md5(src));

  console.log('== a copy cut earlier left its temporary name');
  const next = path.join(root, 'renders', 'v2-master.mp4');
  writeFileSync(partialName(next), 'half');
  await w.copyNew(path.join(root, 'small.txt'), next);
  check('the next copy goes through', readFileSync(next, 'utf8') === 'new' && !existsSync(partialName(next)));

  console.log('== a copy from a missing file');
  const none = path.join(root, 'renders', 'v3-master.mp4');
  let failed = false;
  try { await w.copyNew(path.join(root, 'missing.bin'), none); } catch { failed = true; }
  check('it fails and leaves nothing', failed && !existsSync(none) && !existsSync(partialName(none)));
  console.log(`\n${checks} checks passed`);
}

main().then(() => { rmSync(root, { recursive: true, force: true }); }, (e) => { console.error(e); rmSync(root, { recursive: true, force: true }); process.exit(1); });
