// npx tsx scripts/notify-add.ts --film <film> --kind info|stopped|waits --title "<one line>" [--link page:edit] [--dry-run]
//
// A line in the header bell that only Alma knows: "the upscale stopped: the balance is empty". Everything the
// server can see for itself (cards waiting, jobs ending, takes and music landing, her cut changes) is in the bell
// already; this is for the rest. `waits` stays marked as waiting for the user until they open it.
// The link is written as chat links are (page:edit, page:scenes/S3, page:sound) or as an app path (/films/<film>/edit).
// Writes one file into the harness's data folder (HARNESS_DIR, else harness/ beside this script),
// bell-inbox/<time>.json, a temp name then a rename; the server takes it in within a moment (on its next start when it
// is not running) and removes it. Never writes in a film folder. Prints one line. Exit 0 done, 1 refused.
import { promises as fs } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { cleanAdd } from '../src/lib/bell';
import { pageHref } from '../src/components/shell/AlmaText';

const args = process.argv.slice(2);
const opt = (k: string): string | undefined => { const i = args.indexOf(`--${k}`); return i >= 0 ? args[i + 1] : undefined; };

function stop(why: string): never {
  console.log(`Refused: ${why}`);
  process.exit(1);
}

async function main() {
  const raw = { film: opt('film'), kind: opt('kind'), title: opt('title'), link: opt('link') };
  const a = cleanAdd(raw);
  if (typeof a === 'string') stop(a);
  let link: string | undefined;
  if (a.link) {
    const to = pageHref(a.film, a.link);
    if (!to || to.outside) stop(`--link: "${a.link}" is not a page of the app (page:edit, page:scenes/S3, page:sound …)`);
    link = to.href;
  }
  const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
  const dir = path.join(process.env.HARNESS_DIR || path.join(root, 'harness'), 'bell-inbox');
  const stamp = new Date().toISOString().replace(/[-:]/g, '').replace(/\.\d+Z$/, '');
  const name = `${stamp}-${process.pid}-${Math.random().toString(36).slice(2, 6)}.json`;
  const body = { film: a.film, kind: a.kind, title: a.title, ...(link ? { link } : {}), at: new Date().toISOString() };
  if (args.includes('--dry-run')) { console.log(`Dry run: ${a.kind} · ${a.film} · ${a.title}${link ? ` → ${link}` : ''}`); return; }
  await fs.mkdir(dir, { recursive: true });
  const tmp = path.join(dir, `.${name}.tmp`);
  await fs.writeFile(tmp, `${JSON.stringify(body)}\n`);
  await fs.rename(tmp, path.join(dir, name));
  console.log(`In the bell: ${a.kind} · ${a.film} · ${a.title}${link ? ` → ${link}` : ''}`);
}

main().catch((e) => stop(String((e as Error)?.message ?? e)));
