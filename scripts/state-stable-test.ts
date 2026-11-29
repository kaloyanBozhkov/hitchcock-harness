// npx tsx scripts/state-stable-test.ts
// The same film, built again with nothing changed on disk, gives the same state word for word (src/server/films/state.ts):
// the readers run side by side and pushed their warnings in the order they finished, so a film
// whose content had not changed got a new hash about half the time: a new stamp, a `changed` event instead of `stamp`
// or `same`, a 200 instead of a 304, and a cold open read the state twice).
// On a temp film (deleted after) whose files give warnings from several readers (brief, script, spend, taste,
// review) and a cut folder of several drafts, with every file read held back a random few milliseconds so the readers finish in another order each time:
// - built 12 times, every build has the same content hash (the wire JSON without its time)
// - the warnings come sorted, and all of them are there each time
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import * as nodeFs from 'node:fs';
import { createHash } from 'node:crypto';
import os from 'node:os';
import path from 'node:path';

const root = mkdtempSync(path.join(os.tmpdir(), 'state-stable-test-'));
process.env.HARNESS_DIR = path.join(root, 'harness');
let checks = 0;
function check(what: string, ok: boolean, got?: unknown): void {
  checks++;
  if (!ok) { console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got).slice(0, 600)}`}`); throw new Error(`failed: ${what}`); }
  console.log(`ok · ${what}`);
}

// every file read waits a random 0 to 12 ms: the readers that run side by side finish in a new order each build
const fsp = nodeFs.promises as unknown as Record<string, (...a: unknown[]) => Promise<unknown>>;
for (const name of ['readFile', 'stat', 'lstat', 'readdir', 'access', 'open']) {
  const real = fsp[name];
  if (typeof real !== 'function') continue;
  fsp[name] = async (...a: unknown[]) => {
    await new Promise((r) => setTimeout(r, Math.floor(Math.random() * 12)));
    return real.apply(nodeFs.promises, a);
  };
}

async function main(): Promise<void> {
  const { buildFilmState } = await import('../src/server/films/state');
  const { toWire } = await import('../src/lib/stateWire');
  const repo = path.join(root, 'repo');
  const folder = path.join(repo, 'assets', 'films', 'stable');
  mkdirSync(path.join(folder, 'story'), { recursive: true });
  mkdirSync(path.join(folder, 'review'), { recursive: true });
  mkdirSync(path.join(folder, 'cut'), { recursive: true });
  // cuts whose file times the state lists (post.written: once filled as the stats answered)
  for (let i = 1; i <= 8; i++) writeFileSync(path.join(folder, 'cut', `draft ${i} (480p).mp4`), 'x'.repeat(i));
  mkdirSync(process.env.HARNESS_DIR!, { recursive: true });
  writeFileSync(path.join(folder, 'brief.md'), 'no heading here\n');                       // brief: no "# Title"
  writeFileSync(path.join(folder, 'script.md'), '# Script\n\nno section\n');                // script: no "## Script"
  writeFileSync(path.join(folder, 'spend.md'), '# Spend\n\nnothing spent\n');               // spend: no table
  writeFileSync(path.join(folder, 'story', 'by.json'), '{not json');                       // story: not JSON
  writeFileSync(path.join(folder, 'story', 'settled.json'), '{not json either');
  writeFileSync(path.join(folder, 'review', 'cards.json'), '{"title":"x"}');               // review: no sections
  writeFileSync(path.join(repo, 'taste.md'), '# Taste\n\n| date | film | pick |\n|---|---|---|\n| 2026-11-01 | stable | a | extra |\n'); // taste: cell count
  const film = { slug: 'stable', title: 'Stable', folder, repo, flow: 'video-driven', status: 'in-progress', more: { deliveryFolders: [] } } as never;

  const hashes = new Set<string>();
  const orders = new Set<string>();
  let warnings: string[] = [];
  for (let i = 0; i < 12; i++) {
    const s = await buildFilmState(film);
    const { updatedAt: _t, ...rest } = toWire(s) as unknown as Record<string, unknown>;
    hashes.add(createHash('sha1').update(JSON.stringify(rest)).digest('hex'));
    warnings = s.warnings;
    orders.add(JSON.stringify(s.warnings));
  }
  check('the film gives warnings from several readers', ['brief.md', 'script.md', 'spend.md', 'taste.md', 'review/'].every((f) => warnings.some((w) => w.startsWith(f))), warnings);
  check('the warnings come sorted', JSON.stringify(warnings) === JSON.stringify([...warnings].sort()), warnings);
  check('the same warnings, in the same order, every build', orders.size === 1, [...orders]);
  check('12 builds with the readers finishing in other orders: one content hash', hashes.size === 1, [...hashes]);
  console.log(`\nstate-stable · ${checks} checks passed`);
}

main().catch((e) => { console.error(e); process.exitCode = 1; }).finally(() => rmSync(root, { recursive: true, force: true }));
